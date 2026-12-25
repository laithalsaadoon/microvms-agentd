// SPDX-License-Identifier: Apache-2.0
//! BIND-15 and BIND-16 live tests, invoked by `conformance/run_rs.py` (`drive_preflight`).
//!
//! `preflight` is what both bindings' `preflight` call. Three runs against the real account:
//! one in the suite's region, which must pass and leave the account's VMs and images as they
//! were; one in a region outside the client's measured list, where the region line is only
//! advisory, the service check passes and the report is ok; and one the driver runs with
//! every credential source removed from the environment, which must stop at the credentials
//! check. Each prints its report on stderr as `PREFLIGHT <name>=<ok|fail>` lines. None
//! launches or builds anything.
//!
//! No run here reaches a service that refuses the listing: on 2026-12-25 from 18:58Z to
//! 18:59Z, API version 2025-09-09, `ListMicrovms` and `ListManagedMicrovmImages` answered in
//! every region the test account has enabled (docs/PLATFORM.md). The refusal is proven
//! offline, by `tests/features/request_and_preflight.feature`'s scenario "a service that
//! denies the listing fails the preflight".

use std::sync::Arc;

use microvms_app::testing::{Answer, FakeControlPlane};
use microvms_core::control::transport::Transport;
use microvms_core::control::{ControlPlane, SystemClock};
use microvms_core::preflight::{PreflightReport, preflight, preflight_with};
use microvms_core::prelude::*;
use microvms_core::region::Region;

fn region() -> Region {
    std::env::var("AWS_REGION")
        .unwrap_or_else(|_| "us-east-1".into())
        .parse()
        .expect("a supported region")
}

fn print(label: &str, report: &PreflightReport) {
    for check in &report.checks {
        eprintln!(
            "PREFLIGHT {label} {}={} ran={} fatal={} detail={}",
            check.name,
            if check.ok { "ok" } else { "fail" },
            check.ran,
            check.fatal,
            check.detail
        );
    }
    eprintln!("PREFLIGHT {label} ok={}", report.ok());
}

/// **BIND-15 and BIND-16 in the suite's region.** Every check passes, and the account's VM and
/// image listings are unchanged across it. The conformance driver runs this under the live
/// lock, so no other suite launches in between.
#[tokio::test]
#[ignore = "needs AWS credentials; makes one free read-only call"]
async fn preflight_passes_in_the_suites_region_and_changes_nothing() {
    let plane = ControlPlane::new(region()).await.expect("credentials");
    let before = (
        plane.list_microvms().await.expect("ListMicrovms").len(),
        plane.list_images().await.expect("ListMicrovmImages").len(),
    );
    let report = preflight(Some(region())).await;
    print("suite", &report);
    let after = (
        plane.list_microvms().await.expect("ListMicrovms").len(),
        plane.list_images().await.expect("ListMicrovmImages").len(),
    );
    eprintln!("PREFLIGHT suite vms+images before={before:?} after={after:?}");
    assert!(report.ok(), "{report:#?}");
    assert_eq!(before, after, "a preflight must create nothing");
}

/// The region of the unlisted-region run: one the test account has enabled and
/// `MEASURED_REGIONS` (the regions the Pricing API priced on 2026-10-24) does not name.
const UNLISTED_REGION: &str = "us-west-1";

/// The conformance driver sets this to `1` for the run against AWS. Without it the test
/// below scripts the service, so it also runs wherever `cargo test` does.
const AGAINST_AWS: &str = "MICROVMS_PREFLIGHT_AGAINST_AWS";

/// The unlisted-region run with the service scripted to answer the listing as AWS did on
/// 2026-12-25: one page of `ListManagedMicrovmImages`.
async fn scripted_preflight(region: Region) -> PreflightReport {
    let transport = Arc::new(FakeControlPlane::in_region(region.clone()));
    transport.answer(
        "ListManagedMicrovmImages",
        Answer::ok(
            r#"{"items": [{"imageArn": "arn:aws:lambda:us-west-1:aws:microvm-image:al2023-1",
                           "createdAt": 1750000000, "updatedAt": 1753000000}]}"#,
        ),
    );
    preflight_with(Ok(region), move |region| async move {
        Ok(ControlPlane::with_transport(
            transport as Arc<dyn Transport>,
            region,
            Arc::new(SystemClock::default()),
        ))
    })
    .await
}

/// **BIND-15: in a region outside the measured list the region line is advisory, the service
/// check passes and the report is ok.** Measured 2026-12-25 from 18:58Z to 18:59Z, API
/// version 2025-09-09: `ListManagedMicrovmImages`, the service check's listing, answered in
/// us-west-1 and in every other region the test account has enabled. us-west-1 refused it
/// with an `AccessDeniedException` and no message on 2026-10-24, before AWS's launch post of
/// 2026-11-20 named the region.
///
/// One body, two sources. The conformance driver sets `MICROVMS_PREFLIGHT_AGAINST_AWS=1` and
/// the report comes from AWS; anywhere else the service is scripted to answer, so the same
/// assertions run offline. The `source` line says which, and the driver refuses a scripted
/// one. When `MEASURED_REGIONS` gains us-west-1, point `UNLISTED_REGION` at an enabled region
/// it still lacks.
#[tokio::test]
async fn preflight_in_an_unlisted_region_that_answers_is_ok_and_its_region_line_is_advisory() {
    let region: Region = UNLISTED_REGION.parse().expect("a region name");
    assert!(
        !region.is_measured(),
        "{region} is in MEASURED_REGIONS now, so this run needs another unlisted region"
    );
    let against_aws = std::env::var(AGAINST_AWS).is_ok_and(|value| value == "1");
    let report = if against_aws {
        preflight(Some(region)).await
    } else {
        scripted_preflight(region).await
    };
    eprintln!(
        "PREFLIGHT elsewhere source={}",
        if against_aws { "aws" } else { "scripted" }
    );
    print("elsewhere", &report);
    let region = report.check("region").expect("a region line");
    assert!(region.ran && !region.ok && !region.fatal, "{region:?}");
    let credentials = report.check("credentials").expect("a credentials line");
    assert!(credentials.ran && credentials.ok, "{credentials:?}");
    let service = report.check("service").expect("a service line");
    assert!(service.ran && service.ok, "{service:?}");
    assert!(report.ok(), "{report:#?}");
}

/// **BIND-16: no credentials, no call.** The driver runs this with every credential source
/// removed (`AWS_*` unset, `HOME` empty, instance metadata disabled); the report stops at the
/// credentials line and never sends the listing.
#[tokio::test]
#[ignore = "run by the conformance driver with every credential source removed"]
async fn preflight_without_credentials_makes_no_call() {
    let report = preflight(Some(Region::US_EAST_1)).await;
    print("nocreds", &report);
    let credentials = report.check("credentials").expect("a credentials line");
    assert!(credentials.ran && !credentials.ok, "{credentials:?}");
    let service = report.check("service").expect("a service line");
    assert!(!service.ran, "{service:?}");
    assert!(!report.ok());
}
