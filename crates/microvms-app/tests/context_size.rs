// SPDX-License-Identifier: Apache-2.0
//! The size of a build context: the limit a context is refused over, and the sum of its
//! entries' bytes.
//!
//! The directory reader in `microvms-edges` refuses a context once its running total passes
//! `MAX_CONTEXT_BYTES`. No test reads 5 GiB of files, so nothing in this crate's tests held
//! the constant's value: with one `*` of its arithmetic written as `+` or `/`, the limit
//! falls to between 0 bytes and about 1 GiB, a context S3 would take is refused before
//! upload, and the crate's tests passed all the same. `total_bytes` reports the same quantity
//! for a context in memory, and had no test here either.

use microvms_app::control::context::{BuildContext, ContextEntry, MAX_CONTEXT_BYTES};

/// The limit is S3's maximum object size for one `PutObject`, 5 GiB. The expected value is
/// the byte count written out, so the test doesn't repeat the constant's arithmetic.
///
/// **Falsification**: write any `*` of the constant as `+` or `/` (the six
/// `build-context-limit-*` faults), and this is red.
#[test]
fn the_context_limit_is_five_gibibytes() {
    assert_eq!(MAX_CONTEXT_BYTES, 5_368_709_120);
}

/// A context's size is the sum of its entries' bytes before compression; an empty file adds
/// nothing, and a context with no entries is 0 bytes.
///
/// **Falsification**: return 0 or 1 from `total_bytes` (the two `build-context-total-*`
/// faults), and this is red.
#[test]
fn a_contexts_size_is_the_sum_of_its_entries_bytes() {
    let entry = |name: &str, bytes: &[u8]| ContextEntry {
        name: name.to_string(),
        mode: 0o644,
        bytes: bytes.to_vec(),
    };
    let context = BuildContext::from_entries(vec![
        entry("a", b"abc"),
        entry("b/empty", b""),
        entry("c", b"wxyz"),
    ])
    .expect("three valid names");
    assert_eq!(context.total_bytes(), 7);
    assert_eq!(BuildContext::default().total_bytes(), 0);
}
