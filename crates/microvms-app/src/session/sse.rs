// SPDX-License-Identifier: Apache-2.0
//! Incremental Server-Sent Events parsing, and the typed events the daemon emits.
//!
//! # Incremental because the transport picks the read boundaries
//!
//! A single `data:` line routinely arrives split across two chunks, and a parser that
//! assumes a read boundary is a frame boundary loses output at exactly the moment the
//! stream gets busy. So bytes are buffered until a blank line proves a frame is
//! complete, and a trailing partial frame stays in the buffer.
//!
//! Only the subset the daemon emits is implemented: named events with one `data:` line
//! of JSON, plus the `:` keepalive comments axum sends every fifteen seconds. `id:` and
//! `retry:` are ignored rather than half-supported — the daemon does not send them, and
//! the byte offset is the resume cursor rather than `Last-Event-ID`.
//!
//! # Why not an eventsource crate
//!
//! The daemon's SSE is two field names and three event names, and the interesting part
//! of a client's stream handling is the cursor rather than the framing. An eventsource
//! crate would bring a reconnect policy keyed on `Last-Event-ID`, which is the wrong
//! cursor: it resumes at an event, and this protocol resumes at a byte. The framing
//! parser below is first-party for that reason, not from any aversion to dependencies.

use base64::Engine as _;

use crate::error::{Error, ErrorKind, WireKind};

/// One complete SSE frame: its event name and its raw `data:` text.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Frame {
    pub event: String,
    pub data: String,
}

/// The longest frame terminator, in bytes. See [`find_frame_end`].
const MAX_TERMINATOR_LEN: usize = 4;

/// The ceiling on bytes held for a frame that has not terminated (BIND-22).
///
/// # Why a ceiling at all
///
/// Without one, a peer that sends bytes and never a blank line makes this buffer grow
/// until the process dies. That is not hypothetical for this client: the thing on the
/// other end of the stream is a *proxy* in front of the daemon, and a proxy that answers
/// a stream request with a non-SSE body — an HTML error page, a redirect chain, a chunked
/// response it keeps writing to — produces exactly that shape. There is no frame boundary
/// coming, so no other guard in the parser ever fires.
///
/// # Why 4 MiB
///
/// Sized from the daemon's actual frame sizes, with a large multiple of headroom.
///
/// One `output` event carries one read from a child's pipe, and the daemon reads into a
/// 16 KiB scratch buffer (`Capped::new` in `crates/agentd/src/exec.rs`). Base64 inflates that by
/// 4/3, so the biggest `data:` line the daemon emits is about 22 KiB plus a short JSON
/// envelope — call it 24 KiB. A reattach that replays the 1 MiB stream ring does not
/// change the number: the ring is replayed as its individual chunks, each its own frame,
/// each still one 16 KiB read. `gap` and `exit` frames are tens of bytes.
///
/// 4 MiB is roughly 170 frames' worth of that, which leaves room for a proxy that
/// coalesces reads, for a future daemon with a larger scratch buffer, and for the
/// `stream_buffer_bytes` ring being raised to a few MiB — while staying small enough to be
/// irrelevant against the 512 MiB baseline VM this client talks to. A caller that hits it
/// is not reading a big frame; it is reading something that is not SSE.
///
/// The bound is on the *residue*: [`SseParser::feed`] drains every complete frame first, so
/// a single read that legitimately carries many megabytes of finished frames is not
/// refused. What is refused is a residue that keeps growing across feeds.
pub const MAX_PENDING_BYTES: usize = 4 * 1024 * 1024;

/// Feed bytes, get whole frames out. Holds a partial frame across feeds.
#[derive(Debug, Default)]
pub struct SseParser {
    buffer: Vec<u8>,
    /// How much of `buffer` the terminator scan has already ruled out: no terminator starts
    /// before this index, whatever bytes arrive next.
    ///
    /// The scan resumes here rather than at byte zero. Rescanning from zero on every feed
    /// is quadratic in the size of a partial frame, and the buffer is largest exactly when
    /// the stream is busiest: 800 unterminated 8 KiB reads took 31 seconds to scan and now
    /// take milliseconds.
    ///
    /// It stops one byte less than the longest terminator short of the end of the buffer,
    /// because the first bytes of a terminator that straddles a chunk boundary are held
    /// already, and the bytes still to come decide whether they start one.
    scanned: usize,
}

impl SseParser {
    pub fn new() -> Self {
        Self::default()
    }

    /// Every frame `chunk` completed. Never returns a partial one.
    ///
    /// Fails with [`ErrorKind::Protocol`] once the undelimited residue passes
    /// [`MAX_PENDING_BYTES`] — see that constant for why, and for why the check is on what
    /// is left after draining rather than on what arrived.
    pub fn feed(&mut self, chunk: &[u8]) -> Result<Vec<Frame>, Error> {
        self.buffer.extend_from_slice(chunk);
        let mut frames = Vec::new();
        // Where the next frame starts. Frames are parsed where they lie, and the bytes they
        // took are dropped once, after the last one. Dropping them frame by frame moved the
        // rest of the buffer once per frame, which is quadratic in a read that carries many
        // small frames.
        let mut start = 0;
        // The first search picks up where the last feed's stopped. Starting it at zero
        // instead is what made this quadratic.
        let mut from = self.scanned;
        while let Some((body, consumed)) = find_frame_end(&self.buffer[start..], from) {
            let body_end = start + body;
            if let Some(frame) = parse_frame(&self.buffer[start..body_end]) {
                frames.push(frame);
            }
            start += consumed;
            // The loop ends because each pass starts the next search past the terminator it
            // found. A terminator reported with no width, or a start that stayed where it
            // was, finds the same terminator again without end, and nothing else here would
            // stop it: the parse runs inside the stream's task and doesn't yield. A debug
            // build, which is what the tests are, stops on it instead.
            debug_assert!(
                start > body_end,
                "the scan found a frame that ends at byte {body_end} and starts its next \
                 search at byte {start}, which is not past it, so it would find the same \
                 terminator again"
            );
            // Nothing past the terminator has been looked at yet (the search stopped at the
            // first match), so the next search starts where the next frame does.
            from = 0;
        }
        self.buffer.drain(..start);
        // Back up by one byte less than the longest terminator, because a terminator
        // straddling a chunk boundary has its first bytes inside the already-scanned
        // region.
        self.scanned = self.buffer.len().saturating_sub(MAX_TERMINATOR_LEN - 1);

        if self.buffer.len() > MAX_PENDING_BYTES {
            let held = self.buffer.len();
            // Dropped rather than kept: the stream is over, and holding megabytes that no
            // longer have a reader is the second half of the same bug.
            self.buffer = Vec::new();
            self.scanned = 0;
            return Err(Error::new(
                ErrorKind::Protocol,
                format!(
                    "the event stream sent {held} bytes with no frame terminator, over the \
                     {MAX_PENDING_BYTES}-byte ceiling on undelimited data. The daemon's largest \
                     frame is one 16 KiB pipe read base64-encoded, about 24 KiB, so a residue \
                     this size means the response body is not server-sent events — most often \
                     a proxy answering with an error page instead of the stream."
                ),
            ));
        }
        Ok(frames)
    }

    /// Bytes held for an incomplete frame. Diagnostic; a healthy stream sits at 0.
    pub fn pending(&self) -> usize {
        self.buffer.len()
    }
}

/// Locates the first frame terminator at or after `from`, returning the body length and
/// bytes consumed.
///
/// A frame ends at a blank line, and the wire spelling of that varies: `\n\n`,
/// `\r\n\r\n`, `\r\r`. All three are accepted because a proxy in the path may rewrite
/// line endings, and picking one spelling would work right up until it did not.
fn find_frame_end(buffer: &[u8], from: usize) -> Option<(usize, usize)> {
    let tail = buffer.get(from..)?;
    // One pass, stopping at the first position where a terminator starts. A search per
    // spelling read to the end of the buffer for each spelling that was absent, and did so
    // again for every frame, which is quadratic in a read that carries many frames. The
    // earliest start still wins: a `\n\n` begins only at a `\n`, and at a `\r` the next byte
    // tells `\r\n\r\n` from `\r\r`, so at most one spelling starts at any position and the
    // first hit has no tie to break.
    for (idx, byte) in tail.iter().enumerate() {
        let rest = &tail[idx..];
        let width = match byte {
            b'\n' if rest.starts_with(b"\n\n") => 2,
            b'\r' if rest.starts_with(b"\r\n\r\n") => 4,
            b'\r' if rest.starts_with(b"\r\r") => 2,
            _ => continue,
        };
        let start = from + idx;
        return Some((start, start + width));
    }
    None
}

fn find(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    haystack
        .windows(needle.len())
        .position(|window| window == needle)
}

/// Turns one frame's lines into a [`Frame`], or `None` if it carries no data.
///
/// `None` for a keepalive comment and for a frame with no `data:` line. A frame whose
/// data is not JSON is *not* dropped here — that judgement belongs to [`decode`], which
/// knows which event names carry JSON.
fn parse_frame(raw: &[u8]) -> Option<Frame> {
    let mut event = String::new();
    let mut data_lines: Vec<String> = Vec::new();
    let normalized: Vec<u8> = {
        // `\r\n` and a bare `\r` both become `\n`, so one split handles every spelling.
        let mut out = Vec::with_capacity(raw.len());
        let mut iter = raw.iter().copied().peekable();
        while let Some(byte) = iter.next() {
            if byte == b'\r' {
                if iter.peek() == Some(&b'\n') {
                    iter.next();
                }
                out.push(b'\n');
            } else {
                out.push(byte);
            }
        }
        out
    };

    for line in normalized.split(|byte| *byte == b'\n') {
        // A leading colon is a comment. axum's keepalive is exactly this.
        if line.is_empty() || line.starts_with(b":") {
            continue;
        }
        let (name, value) = match find(line, b":") {
            Some(idx) => (&line[..idx], &line[idx + 1..]),
            None => (line, b"".as_slice()),
        };
        // "If value starts with a single space, remove it" — one space only, since a
        // payload may legitimately begin with whitespace.
        let value = value.strip_prefix(b" ").unwrap_or(value);
        match String::from_utf8_lossy(name).as_ref() {
            "event" => event = String::from_utf8_lossy(value).into_owned(),
            "data" => data_lines.push(String::from_utf8_lossy(value).into_owned()),
            _ => {}
        }
    }

    if data_lines.is_empty() {
        return None;
    }
    Some(Frame {
        event,
        data: data_lines.join("\n"),
    })
}

/// One decoded stream event.
///
/// The payloads are the `protocol` crate's, so a field renamed on the daemon side
/// breaks this build. The one thing added on top is the decoded bytes of an output
/// event: base64 is how arbitrary bytes cross a JSON string, and a caller wants the
/// bytes.
///
/// Not `Clone`, because [`protocol::exec::ExitEvent`] is not — and adding the derive
/// there would be an edit to a crate this lane does not own. No consumer needs it: a
/// stream item is moved to its handler once.
#[derive(Debug)]
pub enum ExecEvent {
    /// Output bytes, with the offset they start at.
    Output {
        stream: protocol::exec::StreamKind,
        offset: u64,
        data: Vec<u8>,
    },
    /// A byte range that is gone for good.
    ///
    /// Surfaced as a typed event rather than logged, because the alternative is reading
    /// a truncated log as a complete one. `from` is inclusive and `to` exclusive, so
    /// `to` is where a cursor resumes.
    Gap { from: u64, to: u64 },
    /// The terminal event. Its absence is what distinguishes a cut connection from a
    /// finished command — the byte sequences are otherwise identical.
    Exit(protocol::exec::ExitEvent),
}

/// Maps one frame onto a typed event.
///
/// Three outcomes, and the middle one is the reason this returns a nested `Result`:
///
/// * `Ok(Some(event))` — a recognized event.
/// * `Ok(None)` — a frame this client does not dispatch. An unknown event name, or a
///   payload that will not parse. Dropped rather than raised, matching the daemon,
///   which degrades a serialization failure to `{}` on purpose instead of taking the
///   connection down: one bad frame must not end an otherwise live stream.
/// * `Err(_)` — an `output` event whose base64 will not decode. Distinct from the
///   above because it is unambiguously corruption of bytes a caller asked for, and
///   silently dropping output is the failure this whole protocol is shaped to prevent.
pub fn decode(frame: &Frame) -> Result<Option<ExecEvent>, Error> {
    match frame.event.as_str() {
        protocol::exec::EVENT_OUTPUT => {
            let Ok(payload) = serde_json::from_str::<protocol::exec::OutputEvent>(&frame.data)
            else {
                return Ok(None);
            };
            let data = base64::engine::general_purpose::STANDARD
                .decode(&payload.output)
                .map_err(|err| {
                    Error::wire(
                        WireKind::ProtocolError,
                        format!(
                            "an output event at offset {} carried undecodable base64, so \
                             those bytes cannot be delivered: {err}",
                            payload.offset
                        ),
                    )
                })?;
            Ok(Some(ExecEvent::Output {
                stream: payload.stream,
                offset: payload.offset,
                data,
            }))
        }
        protocol::exec::EVENT_GAP => {
            let Ok(payload) = serde_json::from_str::<protocol::exec::GapEvent>(&frame.data) else {
                return Ok(None);
            };
            Ok(Some(ExecEvent::Gap {
                from: payload.from,
                to: payload.to,
            }))
        }
        protocol::exec::EVENT_EXIT => {
            let Ok(payload) = serde_json::from_str::<protocol::exec::ExitEvent>(&frame.data) else {
                return Ok(None);
            };
            Ok(Some(ExecEvent::Exit(payload)))
        }
        _ => Ok(None),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn output_frame(offset: u64, bytes: &[u8]) -> String {
        let encoded = base64::engine::general_purpose::STANDARD.encode(bytes);
        format!(
            "event: output\ndata: {{\"offset\":{offset},\"stream\":\"stdout\",\
             \"output\":\"{encoded}\"}}\n\n"
        )
    }

    /// The property the whole parser exists for: a frame split across reads survives.
    ///
    /// Byte-by-byte is the strongest version of the split — every possible boundary is
    /// exercised at once, including inside the `event:` name and inside the base64.
    #[test]
    fn a_frame_split_across_every_possible_read_boundary_still_parses() {
        let wire = output_frame(0, b"hello");
        let mut parser = SseParser::new();
        let mut frames = Vec::new();
        for byte in wire.as_bytes() {
            frames.extend(parser.feed(&[*byte]).expect("under the pending ceiling"));
        }
        assert_eq!(frames.len(), 1, "the split frame did not reassemble");
        assert_eq!(parser.pending(), 0, "a complete stream left bytes behind");

        let event = decode(&frames[0]).expect("decodes").expect("is an event");
        match event {
            ExecEvent::Output { offset, data, .. } => {
                assert_eq!(offset, 0);
                assert_eq!(data, b"hello");
            }
            other => panic!("expected output, got {other:?}"),
        }
    }

    /// Several frames in one read all come out, in order.
    #[test]
    fn one_read_carrying_three_frames_yields_three() {
        let wire = format!(
            "{}{}{}",
            output_frame(0, b"a"),
            output_frame(1, b"b"),
            "event: exit\ndata: {\"exit_code\":0,\"signal\":null,\"truncated\":false,\
             \"writers_may_be_alive\":false,\"offset\":2}\n\n"
        );
        let mut parser = SseParser::new();
        let frames = parser
            .feed(wire.as_bytes())
            .expect("under the pending ceiling");
        assert_eq!(frames.len(), 3);
        assert!(matches!(
            decode(&frames[2]).expect("decodes"),
            Some(ExecEvent::Exit(_))
        ));
    }

    /// A trailing partial frame is held, not emitted and not lost.
    #[test]
    fn a_trailing_partial_frame_is_held_until_it_completes() {
        let wire = output_frame(0, b"xyz");
        let (head, tail) = wire.split_at(wire.len() - 4);
        let mut parser = SseParser::new();
        assert!(
            parser
                .feed(head.as_bytes())
                .expect("under the pending ceiling")
                .is_empty(),
            "an incomplete frame was emitted"
        );
        assert!(parser.pending() > 0);
        let frames = parser
            .feed(tail.as_bytes())
            .expect("under the pending ceiling");
        assert_eq!(frames.len(), 1);
    }

    /// The scan cursor does not skip a terminator that straddles a chunk boundary.
    ///
    /// This is the way a resumed scan gets it wrong: the previous feed ended part-way
    /// through the blank line, so the terminator's first bytes are inside the region
    /// already ruled out. Every split of every spelling is exercised, which is what makes
    /// the back-up-by-terminator-length-minus-one arithmetic pinned rather than sampled.
    ///
    /// **Falsification** — resume the scan at `self.scanned` with no back-up and the
    /// `\r\n\r\n` and `\r\r` splits stop producing a frame at all.
    #[test]
    fn a_terminator_straddling_a_chunk_boundary_is_still_found() {
        for terminator in ["\n\n", "\r\n\r\n", "\r\r"] {
            let wire = format!("event: gap\ndata: {{\"from\":0,\"to\":4}}{terminator}");
            for split in 1..wire.len() {
                let mut parser = SseParser::new();
                let mut frames = Vec::new();
                frames.extend(
                    parser
                        .feed(&wire.as_bytes()[..split])
                        .expect("under the pending ceiling"),
                );
                frames.extend(
                    parser
                        .feed(&wire.as_bytes()[split..])
                        .expect("under the pending ceiling"),
                );
                assert_eq!(
                    frames.len(),
                    1,
                    "{terminator:?} split at {split} did not reassemble"
                );
                assert_eq!(
                    parser.pending(),
                    0,
                    "{terminator:?} split at {split} left bytes behind"
                );
                assert!(matches!(
                    decode(&frames[0]).expect("decodes"),
                    Some(ExecEvent::Gap { from: 0, to: 4 })
                ));
            }
        }
    }

    /// An undelimited stream is refused at the ceiling rather than buffered forever (BIND-22).
    ///
    /// [`ErrorKind::Protocol`] and therefore **not retryable**, which is the half that
    /// matters to `exec::Attach`: a reconnect into the same non-SSE body would refill the
    /// buffer `max_reconnects` times over.
    ///
    /// **Falsification** — drop the ceiling check and the parser accepts every chunk, so
    /// `expect_err` panics.
    #[test]
    fn an_unterminated_stream_is_refused_at_the_pending_ceiling() {
        let mut parser = SseParser::new();
        // 8 KiB with no blank line anywhere, which is what a proxy's HTML error page or a
        // redirect chain looks like to this parser.
        let chunk = vec![b'x'; 8 * 1024];
        let mut fed = 0usize;
        loop {
            match parser.feed(&chunk) {
                Ok(frames) => {
                    assert!(frames.is_empty(), "undelimited data produced a frame");
                    fed += chunk.len();
                    assert!(
                        parser.pending() <= MAX_PENDING_BYTES,
                        "the buffer passed the ceiling without erroring: {}",
                        parser.pending()
                    );
                    assert!(
                        fed <= MAX_PENDING_BYTES + chunk.len(),
                        "the ceiling never fired"
                    );
                }
                Err(err) => {
                    assert_eq!(err.kind(), ErrorKind::Protocol);
                    assert!(
                        !err.retryable(),
                        "a reconnect would refill the buffer from the same body"
                    );
                    assert_eq!(
                        err.wire_kind(),
                        None,
                        "no status produced this; it is a client-side ceiling"
                    );
                    let message = err.to_string();
                    assert!(
                        message.contains(&MAX_PENDING_BYTES.to_string()),
                        "the message must name the ceiling: {message}"
                    );
                    assert!(
                        message.contains("no frame terminator"),
                        "the message must say what was wrong: {message}"
                    );
                    assert_eq!(
                        parser.pending(),
                        0,
                        "the refused bytes are dropped, not held for a reader that is gone"
                    );
                    return;
                }
            }
        }
    }

    /// Scanning is linear in the buffer, not quadratic.
    ///
    /// The measured shape of the defect: 800 unterminated 8 KiB reads — 6.4 MiB, one read
    /// under the ceiling per feed — rescanned from byte zero every time.
    ///
    /// **The budget is 10 s for a workload that takes ~0.75 s fixed and ~160 s broken.**
    /// Deliberately nowhere near the fixed figure, because the two populations are 200x
    /// apart and the only way to lose that discrimination is to make the threshold tight
    /// enough for load to cross it. It was 500 ms and did exactly that: measured
    /// 2026-08-09 on a 16-core box at load average 26, the fixed path took 706-847 ms
    /// across nine runs and this assertion failed every time — a red gate over code with
    /// no defect in it, which is the failure mode that teaches people to skip a gate.
    /// A 13x margin over the fixed path still leaves a 16x margin under the broken one.
    ///
    /// **Falsification** — replace `from` with `0` in `feed` and this takes 160 s
    /// (verified 2026-08-09), so the guard fails by two orders of magnitude rather than
    /// by a hair.
    #[test]
    fn scanning_an_unterminated_buffer_stays_linear() {
        let chunk = vec![b'x'; 8 * 1024];
        let started = tokio::time::Instant::now();
        let mut parser = SseParser::new();
        for _ in 0..800 {
            // A feed that trips the ceiling resets the buffer, which would hide the
            // quadratic scan — so the parser is rebuilt instead of being allowed to grow
            // past it, and each iteration still scans a buffer the old code rescanned
            // whole.
            if parser.pending() + chunk.len() > MAX_PENDING_BYTES {
                parser = SseParser::new();
            }
            parser.feed(&chunk).expect("under the pending ceiling");
        }
        let elapsed = started.elapsed();
        assert!(
            elapsed < std::time::Duration::from_secs(10),
            "800 x 8 KiB unterminated feeds took {elapsed:?}, over the 10s budget; the \
             quadratic rescan is back (the linear path is ~0.75s even under heavy load, \
             and the quadratic one is ~160s)"
        );
    }

    /// Parses `read` as one read on a thread of its own and waits `budget` for it. Returns the
    /// frames, the bytes still held and the time the parse took, or `None` when the parse had
    /// not returned by then.
    ///
    /// A test can't interrupt a parse, so the wait is what's bounded: a scan that stops
    /// advancing never returns, and a quadratic one returns minutes or hours later, after
    /// whatever runs the test has given up on it. A parse that panics fails the test with its
    /// own message. One that runs out of time is left running until the test process exits.
    fn parse_one_read_within(
        read: Vec<u8>,
        budget: std::time::Duration,
    ) -> Option<(Vec<Frame>, usize, std::time::Duration)> {
        let (sender, receiver) = std::sync::mpsc::channel();
        let parse = std::thread::spawn(move || {
            let mut parser = SseParser::new();
            let started = tokio::time::Instant::now();
            let frames = parser.feed(&read).expect("under the pending ceiling");
            let elapsed = started.elapsed();
            // The receiver is gone only when the wait below gave up.
            let _ = sender.send((frames, parser.pending(), elapsed));
        });
        match receiver.recv_timeout(budget) {
            Ok(parsed) => Some(parsed),
            Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => {
                let panic = parse
                    .join()
                    .expect_err("the parse thread ended with no result");
                std::panic::resume_unwind(panic)
            }
            Err(std::sync::mpsc::RecvTimeoutError::Timeout) => None,
        }
    }

    /// A read that holds many frames is parsed in time linear in its size.
    ///
    /// The test above is the buffer with no terminator in it. This is the other end: a read
    /// of blank lines, where every second byte ends a frame. The parser used to search the
    /// rest of the buffer for each terminator spelling once per frame, and a read of blank
    /// lines holds one spelling only, so two of the three searches read to the end every
    /// time. It also moved the rest of the buffer down once per frame. Both costs grow with
    /// the square of the read.
    ///
    /// Two reads, because the two costs are orders of magnitude apart. Measured 2026-12-22
    /// in the dev profile on a 16-core host at load average 5:
    ///
    /// | Read | Now | A search per spelling per frame | The rest moved once per frame |
    /// |---|---|---|---|
    /// | 64 KiB | 6 ms | 36 s | 19 ms |
    /// | 4 MiB | 0.4 s | not run (about 40 hours, by the square) | 80 s |
    ///
    /// **The budgets are 2 s for the 64 KiB read and 10 s for the 4 MiB one.** Each sits far
    /// from both populations, for the reason the test above gives: a threshold near the
    /// passing figure goes red under load over code with no defect in it. The first is 330
    /// times the passing figure and an 18th of the failing one. The second is 25 times the
    /// passing figure and an 8th of the failing one, and it is the read that shows the move:
    /// at 64 KiB the move costs milliseconds either way. The code this replaced fails on the
    /// first read and stops there.
    ///
    /// **The test stops at the budget.** Each read is parsed on a thread of its own and waited
    /// for no longer than its budget (`parse_one_read_within`), so a quadratic parse fails
    /// here in 2 s or 10 s whatever it costs. A comparison made once the parse has returned
    /// makes the failing run as long as the parse, and how long that is depends on the
    /// machine: with the move seeded at 0e205571 on 2026-12-25, the 4 MiB read took 45 s on a
    /// 32-vCPU Linux build box and 175 s on one hosted CI runner, and on another it was still
    /// running when the run was stopped at 900 s, before the test could report anything.
    ///
    /// Proven by FAIL_TO_PASS against the search per spelling, and seeded as
    /// `sse-consumed-bytes-dropped-per-frame` in `verify/guards/faults/sse.toml` for the move.
    #[test]
    fn a_read_dense_with_frame_terminators_stays_linear() {
        for (size, budget) in [
            (64 * 1024, std::time::Duration::from_secs(2)),
            (MAX_PENDING_BYTES, std::time::Duration::from_secs(10)),
        ] {
            let Some((frames, pending, elapsed)) = parse_one_read_within(vec![b'\n'; size], budget)
            else {
                panic!(
                    "one {size}-byte read of blank lines took longer than the {budget:?} budget, \
                     and the test stopped waiting for it; parsing a read that holds many frames \
                     is quadratic again"
                )
            };
            assert!(frames.is_empty(), "a blank line produced a frame");
            assert_eq!(pending, 0, "an even run of blank lines left bytes");
            assert!(
                elapsed < budget,
                "one {size}-byte read of blank lines took {elapsed:?}, over the {budget:?} \
                 budget; parsing a read that holds many frames is quadratic again"
            );
        }
    }

    /// The next feed's scan starts exactly one byte less than the longest terminator before
    /// the end of what the parser holds.
    ///
    /// The frames can pin that figure from one side only. Backing up by less loses a
    /// terminator split across two reads, which the straddle test above and the fuzz harness
    /// catch. Backing up by more loses nothing a caller can see: the bytes before that point
    /// were searched already and none of them starts a terminator, so the same frames come
    /// out and the only difference is a byte or two read twice. So this reads the cursor
    /// itself, after reads of every length around the back-up and after a read that ends
    /// part-way into its second frame.
    ///
    /// **Falsification** — back up by `MAX_TERMINATOR_LEN + 1` or by `MAX_TERMINATOR_LEN / 1`
    /// where `feed` sets `self.scanned`, and the cursor is two bytes or one byte early. Both
    /// are seeded in `verify/guards/faults/sse.toml`, as `sse-scan-backs-up-two-bytes-more`
    /// and `sse-scan-backs-up-one-byte-more`.
    #[test]
    fn the_next_scan_starts_one_byte_less_than_the_longest_terminator_back() {
        for (held, resumes_at) in [
            (10, 7),
            (0, 0),
            (1, 0),
            (3, 0),
            (4, 1),
            (5, 2),
            (8 * 1024, 8 * 1024 - 3),
        ] {
            let mut parser = SseParser::new();
            let frames = parser
                .feed(&vec![b'x'; held])
                .expect("under the pending ceiling");
            assert!(frames.is_empty(), "undelimited data produced a frame");
            assert_eq!(parser.pending(), held);
            assert_eq!(
                parser.scanned, resumes_at,
                "with {held} bytes held, the next scan starts at byte {} and not at byte \
                 {resumes_at}",
                parser.scanned
            );
        }

        // What counts is what is held after the frames are taken out, not the read.
        let mut parser = SseParser::new();
        let frames = parser
            .feed(b"data: 1\n\ndata: 2\n")
            .expect("under the pending ceiling");
        assert_eq!(frames.len(), 1);
        assert_eq!(
            parser.pending(),
            8,
            "the second frame's eight bytes are held"
        );
        assert_eq!(
            parser.scanned, 5,
            "with eight bytes held after a frame, the next scan starts at byte {} and not at \
             byte 5",
            parser.scanned
        );
    }

    /// Parses `stream` as one read, and fails when the parse has not returned in five seconds
    /// (`parse_one_read_within` is the wait).
    fn parse_one_read_within_five_seconds(stream: &[u8]) -> (Vec<Frame>, usize) {
        let Some((frames, pending, _)) =
            parse_one_read_within(stream.to_vec(), std::time::Duration::from_secs(5))
        else {
            panic!(
                "parsing one {}-byte read had not returned after 5s; the scan is not advancing",
                stream.len()
            )
        };
        (frames, pending)
    }

    /// Every pass of the scan starts its next search past the terminator it found, so a read
    /// is parsed in a bounded number of passes and comes back.
    ///
    /// The frames are checked too, but the reason for this test is the return. A search that
    /// reports a terminator with no width, or a start that doesn't move, sends `feed` round
    /// the same terminator forever, and then no assertion after the call is ever reached.
    /// Every other test that completes a frame hangs the same way, 87 of the crate's 629 unit
    /// tests when this was written, so `feed` checks the advance itself in a debug build and
    /// this test holds that check. The first read starts with a blank line, which puts a
    /// terminator at byte zero: a product of the terminator's start is zero there, and so is
    /// a start that is multiplied instead of added to. The second has a frame under each of
    /// the three spellings, each further in than its terminator is wide.
    ///
    /// **Falsification** — in `feed`, write `start *= consumed`; or have `find_frame_end`
    /// answer `Some((0, 0))` or `Some((1, 0))` whatever it is given, or return
    /// `start * width` or `start - width` as the bytes consumed. Each is seeded in
    /// `verify/guards/faults/sse.toml`, and each stops on `feed`'s check or on the
    /// subtraction, where it would otherwise never return.
    #[test]
    fn every_pass_of_the_scan_starts_past_the_terminator_it_found() {
        let (frames, pending) = parse_one_read_within_five_seconds(b"\n\ndata: a\n\n");
        assert_eq!(
            frames,
            [Frame {
                event: String::new(),
                data: "a".to_owned(),
            }],
            "a blank line, then one frame"
        );
        assert_eq!(pending, 0, "a read of whole frames left bytes behind");

        let (frames, pending) =
            parse_one_read_within_five_seconds(b"data: a\n\ndata: b\r\n\r\ndata: c\r\r");
        let data: Vec<&str> = frames.iter().map(|frame| frame.data.as_str()).collect();
        assert_eq!(data, ["a", "b", "c"], "one frame under each spelling");
        assert_eq!(pending, 0, "a read of whole frames left bytes behind");
    }

    /// All three blank-line spellings terminate a frame, because a proxy may rewrite
    /// line endings and picking one spelling works right up until it does not.
    #[test]
    fn every_blank_line_spelling_terminates_a_frame() {
        for terminator in ["\n\n", "\r\n\r\n", "\r\r"] {
            let wire = format!("event: gap\r\ndata: {{\"from\":0,\"to\":4}}{terminator}");
            let mut parser = SseParser::new();
            let frames = parser
                .feed(wire.as_bytes())
                .expect("under the pending ceiling");
            assert_eq!(frames.len(), 1, "{terminator:?} did not terminate a frame");
            assert!(matches!(
                decode(&frames[0]).expect("decodes"),
                Some(ExecEvent::Gap { from: 0, to: 4 })
            ));
        }
    }

    /// A keepalive is a comment with no data, and it must not surface as an event —
    /// otherwise fifteen seconds of silence looks like output.
    #[test]
    fn a_keepalive_comment_is_not_a_frame() {
        let mut parser = SseParser::new();
        assert!(
            parser
                .feed(b":\n\n")
                .expect("under the pending ceiling")
                .is_empty()
        );
        assert!(
            parser
                .feed(b": keep-alive-text\n\n")
                .expect("under the pending ceiling")
                .is_empty()
        );
        assert_eq!(parser.pending(), 0);

        // And it does not disturb a real frame that follows it on the same read.
        let wire = format!(":\n\n{}", output_frame(0, b"real"));
        let mut parser = SseParser::new();
        assert_eq!(
            parser
                .feed(wire.as_bytes())
                .expect("under the pending ceiling")
                .len(),
            1
        );
    }

    /// One space after the colon is stripped, a second is payload.
    ///
    /// The daemon writes `data: {...}`, and a parser that stripped all leading
    /// whitespace would corrupt any payload that meant to start with a space.
    #[test]
    fn exactly_one_leading_space_is_stripped_from_a_field_value() {
        let mut parser = SseParser::new();
        let frames = parser
            .feed(b"event:  gap\ndata:  {\"from\":1,\"to\":2}\n\n")
            .expect("under the pending ceiling");
        assert_eq!(frames.len(), 1);
        assert_eq!(frames[0].event, " gap", "more than one space was stripped");
        assert_eq!(frames[0].data, " {\"from\":1,\"to\":2}");
        // serde_json tolerates the leading space, so the event still decodes — but the
        // event *name* no longer matches, which is the failure this would cause.
        assert!(
            decode(&frames[0]).expect("decodes").is_none(),
            "a mis-stripped name must not resolve to a known event"
        );
    }

    /// An unknown event name and unparseable data are both dropped, matching the
    /// daemon's own degradation. One bad frame must not end a live stream (BIND-22).
    #[test]
    fn an_unrecognized_or_unparseable_frame_is_dropped_rather_than_raised() {
        let mut parser = SseParser::new();
        let frames = parser
            .feed(
                b"event: something-new\ndata: {}\n\n\
              event: gap\ndata: not json at all\n\n",
            )
            .expect("under the pending ceiling");
        assert_eq!(frames.len(), 2);
        for frame in &frames {
            assert!(
                decode(frame).expect("no error").is_none(),
                "{frame:?} should be dropped"
            );
        }
    }

    /// Undecodable base64 in an *output* event is an error, not a drop or a panic (BIND-22).
    ///
    /// The one place a drop would be wrong: those are bytes the caller asked for, and
    /// silently losing output is the failure the gap event exists to make impossible.
    #[test]
    fn undecodable_output_base64_is_an_error_rather_than_a_silent_drop() {
        let mut parser = SseParser::new();
        let frames = parser.feed(
            b"event: output\ndata: {\"offset\":7,\"stream\":\"stdout\",\"output\":\"!!!!\"}\n\n",
        ).expect("under the pending ceiling");
        let err = decode(&frames[0]).expect_err("bad base64 must be reported");
        assert!(err.to_string().contains('7'), "{err}");
    }

    /// A multi-line `data:` payload joins with newlines, as the spec says.
    #[test]
    fn a_multi_line_data_payload_joins_with_newlines() {
        let mut parser = SseParser::new();
        let frames = parser
            .feed(b"event: gap\ndata: {\"from\":0,\ndata: \"to\":5}\n\n")
            .expect("under the pending ceiling");
        assert_eq!(frames.len(), 1);
        assert_eq!(frames[0].data, "{\"from\":0,\n\"to\":5}");
        assert!(matches!(
            decode(&frames[0]).expect("decodes"),
            Some(ExecEvent::Gap { from: 0, to: 5 })
        ));
    }
}
