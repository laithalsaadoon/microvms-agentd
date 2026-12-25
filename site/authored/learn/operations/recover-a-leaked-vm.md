---
title: Recover a leaked VM
description: What the local ledger says you left behind after an interrupted run, how to terminate it by id, and how to ask the account directly instead of trusting a teardown message.
editUrl: false
sidebar:
  order: 8
---

```bash
microvm ls                                  # what this CLI created and could not confirm it deleted
microvm history <microvm-id-or-name>        # what was asked of one VM and what the platform reported
microvm terminate <microvm-id> --wait       # wait for VM termination
mise run live:verify-clean                  # ask the account, independently of the code that cleaned up
```

After an interrupted run, inspect the local ledger, compare it with AWS, and
use `terminate` for resources that should no longer exist. Keep cleanup reports until
you have confirmed the intended resources are gone.

## 1. Ask the ledger

```bash
microvm ls
```

`ls` lists what this CLI created and could not confirm it deleted. It reads the local ledger rather than asking AWS, deliberately: the question it answers is "what did I leave behind", and the resources to inspect are the ones a killed process never got to report, which no listing call can attribute back to a command that died. Each run's ledger is one JSON file under `~/.microvm/runs` (or `--state-dir`, or `$MICROVM_STATE_DIR`), written before each delete is attempted, so the identifiers survive a process that died inside the call. A run with a non-empty `leaked` list is marked as an alarm, the human rendering prints `LEAKED (still billing): <identifier>`, and the trailing count reads "N run(s), M with something still billing".

That is a ledger, not the account, and the output says so: every `ls` envelope carries `source: "local-ledger"`, and the header names the state directory it read. An entry can outlive the resource it names, because the ledger records what this CLI could not confirm it deleted, which is a different question from what exists. `microvm ls --remote` asks that second question through the same control plane every other command uses, listing the account's MicroVMs and images and judging each identifier in an entry's `leaked` list: the entry is `live` when one of them is still listed alive, `gone` when every one is a MicroVM id or image ARN the listings no longer carry, and `unjudged` when one of them is something those listings can't see at all, a `/aws/lambda-microvms/...` log group above all. A record from another region is `unjudged` too. Whatever is alive that no entry names is reported under `remote.unknownToLedger`, which is how a sibling client's leftovers show up. `microvm ls --remote --prune` removes the files of `gone` entries and lists them in `pruned`; a `live` or `unjudged` record is never removed, because for a leaked log group the ledger file is the only pointer there is.

`--watch` re-reads the ledger on an interval until Ctrl-C, with `--interval-sec` (default 2) and `--max-refreshes`. It makes zero platform calls, and in particular never polls `/v1/health`, which is the call that resets a VM's idle timer, so watching keeps nothing alive and bills for nothing. `--watch` and `--remote` do not combine.

Run `ls` before anything else touches the account after an interruption. A `leaked` list is both a bill and a clue.

## 2. Read one VM's history

```bash
microvm history <microvm-id-or-name>
```

`history` prints what was asked of one MicroVM and what the platform reported back, from the local per-VM history appended by `run`, `quickstart`, `agent-up`, `exec`, `agent-prompt`, `suspend`, `resume`, and `terminate`. `run`, `resume`, and `health` also append each lifecycle hook the daemon reports it observed. The record survives terminate on purpose, because a caller attesting over a run needs it precisely after the VM is gone. It shows what the daemon and the control plane reported, never what a process inside the guest did between execs.

## 3. Terminate by id

```bash
microvm terminate <microvm-id> --wait
microvm terminate <microvm-id> --delete-image --image-identifier <image-arn> --image-name <image-name>
```

`terminate` takes the MicroVM id as its positional argument, or a registered name, which is resolved locally. `--wait` waits for `TERMINATED` rather than returning as soon as the call is accepted. `--delete-image` also deletes the image: for a VM this state directory launched with `run --keep`, the run record already names the image and its name, so `--image-identifier` and `--image-name` are overrides; for a VM launched elsewhere, pass them, and the CLI names the build log group, `/aws/lambda-microvms/<image-name>`, which the service created and Terraform never owns. The teardown envelope carries `leaked` and `undeletedLogGroups`, so a partial success is still machine readable.

An image refuses deletion while its VM is still terminating, so one pass is sometimes not enough. Deleting the image early also saves nothing, because its snapshot has a one-week minimum retention; a leaked image is a small bill and a leaked running VM is the one to hurry for.

## Clean up a job's images by prefix

Preview the images and VMs belonging to an image-name prefix, preserving the image
currently in use:

Destructive cleanup selects VMs by image. It can stop every VM using a selected
image outside the keep-list, including VMs from other runners. The sweep cannot
identify one failed runner among users of a shared image. Put shared images on the
keep-list, or give each job a separate image-name prefix.

```bash
microvm gc --prefix my-job- --keep my-job-current --json
microvm gc --prefix my-job- --keep my-job-current --yes --json
```

The first command only lists candidates. With `--yes`, cleanup stops the selected
VMs and confirms their shutdown before requesting image deletion. It confirms each
image deletion before reporting success. Repeat `--keep` for more exact image
names or ARNs. Cleanup preserves those images and their VMs.

The prefix must be nonempty and match the start of an image name. The report lists
scoped resources and confirmed outcomes. Inspect `failures` and `imagesInUse`
before declaring cleanup complete. A concurrent launch can keep an image in use.
The sweep reports that image for a later attempt. Clean up build log groups and
local ledger records separately.

The SDKs expose the same operation:

```python
preview = plane.sweep("my-job-", keep=["my-job-current"])
report = plane.sweep("my-job-", keep=["my-job-current"], dry_run=False)
```

```javascript
const preview = await plane.sweep('my-job-', { keep: ['my-job-current'] });
const report = await plane.sweep('my-job-', {
  keep: ['my-job-current'], dryRun: false,
});
```

List summaries include the VM's start time in Unix seconds (`started_at` in
Python, `startedAt` in JavaScript and command JSON). When the service omits the
timestamp, the summary has no start time. Preserve resources with unknown ages
when cleaning up by age.

## 4. Ask the account, never the teardown

```bash
mise run live:verify-clean
./tools/verify-clean.py --delete
```

`live:verify-clean` queries the account directly and is independent of the
code that did the cleanup. Service-created log groups can remain after
Terraform destroys the resources it owns. It classifies the remaining resources. A **leak** is something still costing money that nothing intends to keep: a live MicroVM, an image, a log group. **Standing** is the Terraform stack, which you may keep applied on purpose. **Pending** is a deletion still in flight, where the right response is to re-run in a minute. Exit 0 when nothing leaked, 1 otherwise. `--delete` removes the leaks and leaves the stack to `terraform destroy`, and expect to run it more than once, because an image refuses deletion while its VM is still terminating.

Its scope is the resource prefixes selected by the script; inspect that scope
before using `--delete`. It is not an inventory of every resource in the account. It needs the repository (`tools/verify-clean.py` runs under `uv`) and credentials for the account. [Run the live suite](/learn/operations/run-the-live-suite/) puts it at the end of every billable run.

## 5. Trace an incomplete cleanup

`run` tears down by default, and an interruption after launch is `ERR_INTERRUPTED` (exit 11): teardown ran, and any leak is named in the envelope's `data.leaked`. A process killed before it could report leaves the ledger entry that `ls` reads. A run under `--keep` is a leak you asked for, and its name is released when the terminate is accepted, so a `--vm-name` refused with `ERR_NAME_TAKEN` (exit 14) means a record still holds it. A VM that ended some other way, at its maximum duration or through another client, leaves its record behind: `microvm names` lists the registry without the records' secrets, and `microvm names --delete NAME` clears one.

Some things that look like leaks are not. A VM the idle policy suspended and then kept past its `--suspended-sec` window was terminated by the platform, and a resume fails because there is nothing to resume: `microvm resume` and the SDKs' `ControlPlane.resume` report `ERR_WINDOW_CLOSED` (exit 8) with the state and `stateReason` the service reported. A `Sandbox` that launched the VM reads the service state before it resumes, so it resumes a VM the idle policy suspended and reports the same `ERR_WINDOW_CLOSED` for one that has ended. VMs you suspended with `microvm suspend` outlasted that window, resuming about 910 s into a 60 s window (measured 2026-10-12, us-east-1), which AWS doesn't promise. And a build log group under `/aws/lambda-microvms/` outliving `terraform destroy` is expected; it is why `verify-clean` exists.

## 6. A name registered on another machine

The registry is local, so a name registered elsewhere is unknown here and fails with `ERR_PRECONDITION` naming the directory it looked in. The MicroVM id is accepted directly by every identifier-taking command. To make the name work here, adopt the record:

```bash
ssh other cat ~/.microvm/runs/names/dev.json | microvm attach --from -
```

:::agent

**For an agent.** Read `data.leaked` on every failure envelope before doing anything else, and run `microvm ls --remote --json` at the start of a session that follows an interrupted one. Use `remote.entries[].status` to sort the entries, then read the `leaked` list of every entry that isn't `gone`: a `live` entry's list names what still bills, and an `unjudged` entry's list names what the listings can't see, which is where a service-created log group shows up. A `gone` entry names only MicroVM ids and image ARNs the account no longer carries, so its `leaked` list can be skipped. A leaked identifier is the remedy for a `CREATING` image or a service-created log group, because there is no second way to find them; that's why `--prune` leaves an `unjudged` record alone. Never conclude the account is clean from a teardown envelope; `mise run live:verify-clean` is the check, and exit 1 from it means something still bills.

:::
