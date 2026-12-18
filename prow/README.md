### Installation

- install this `job` command
```yaml
$ cd prow/

$ pip3 install -e .

$ pip3 list|grep job
job                      1.0.8     /Users/jianzhang/goproject/src/github.com/openshift/release-tests/prow
```
- check if it's ready
```yaml
$ job
Usage: job [OPTIONS] COMMAND [ARGS]...

  "This job tool based on Prow REST API(https://github.com/kubernetes/test-
  infra/issues/27824), used to handle those remote_api jobs.

Options:
  --version             Show the version and exit.
  --debug / --no-debug
  --help                Show this message and exit.

Commands:
  get_results               Return the Prow job executed info.
  run                       Run a job and save results to /tmp/prow-jobs.csv
  run_image_consistency_check  Run image consistency check Prow job.
  run_stage_testing         Run stage testing Prow job for a given payload.
```

### Run job

- Get the Prow token

Login https://console.core.ci.openshift.org/k8s/cluster/projects. On the **Log in with** screen, select **RedHat_Internal**. Then click **your-personal-account** -> `Copy login command` -> `Display Token`, you will get it like below:
```console
oc login --token=<your-prow-token> --server=https://api.master.ci.devcluster.openshift.com:6443
```

- Set environment variables
```console
$ export APITOKEN=<your-prow-token>
$ export GITHUB_APP_WRITER_ID=<ert-writer-app-id>
$ export GITHUB_APP_WRITER_PRIVATE_KEY=/path/to/ert-writer.pem
$ export GITHUB_APP_READER_ID=<ert-reader-app-id>
$ export GITHUB_APP_READER_PRIVATE_KEY=/path/to/ert-reader.pem
```

- Both job submission and status checks require `APITOKEN`. The client uses Gangway for public and private jobs, including `job get_results <job-id>`.
- `jobctl` uses the **Writer** App on `openshift/release-tests`.
- `job` uses **Writer** for `release-tests` Contents API and **Reader** for `openshift/release`.
- `selector.AutoReleaseJobs` uses **Reader** on `openshift/release`.
- `selector.TestJobRegistryUpdater` uses **Writer** on `openshift/release-tests` (branch + PR to `main`).

- An example to run a job on a specific payload for **e2e test**.
```console
$ job run periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14 --payload quay.io/openshift-release-dev/ocp-release:4.11.0-assembly.art6883.2
Debug mode is off
Returned job id: 2ff60863-b9f1-40ca-9eb1-caefb6d44dff
2ff60863-b9f1-40ca-9eb1-caefb6d44dff 2023-06-06T07:22:17Z https://qe-private-deck-ci.apps.master.ci.devcluster.openshift.com/view/gs/qe-private-deck/logs/periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14/1665982424904896512
```

- An example to run a upgrade job on specific payloads for **upgrade test**.
```console
MacBook-Pro:~ jianzhang$ job run --upgrade_to quay.io/openshift-release-dev/ocp-release:4.11.0-assembly.art6883.3 periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14 
Debug mode is off
Returned job id: 773f7076-ecc0-433f-aae1-e4dd09bcdf25
periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14 None 773f7076-ecc0-433f-aae1-e4dd09bcdf25 2023-06-07T04:09:33Z https://qe-private-deck-ci.apps.master.ci.devcluster.openshift.com/view/gs/qe-private-deck/logs/periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14/1666296310531100672
``` 
or
```console
MacBook-Pro:~ jianzhang$ job run --upgrade_to quay.io/openshift-release-dev/ocp-release:4.11.0-assembly.art6883.3 periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14 --upgrade_from registry.ci.openshift.org/ocp/release:4.10.0-0.nightly-2023-06-05-210256
Debug mode is off
Returned job id: 3ebe0a6e-ea5c-4c96-9ca4-295074f9eaa3
periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14 None 3ebe0a6e-ea5c-4c96-9ca4-295074f9eaa3 2023-06-07T06:15:10Z https://qe-private-deck-ci.apps.master.ci.devcluster.openshift.com/view/gs/qe-private-deck/logs/periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14/1666327924111839232
```

### Run stage testing

Run the stage testing Prow job for a given release payload. The job name is version-specific and constructed automatically from the payload URL.

```console
$ job run_stage_testing -p quay.io/openshift-release-dev/ocp-release:4.19.1-x86_64
Stage testing job name: periodic-ci-openshift-openshift-tests-private-release-4.19-stage-testing-e2e-aws-ipi
Stage testing job id: a1b2c3d4-e5f6-7890-abcd-ef1234567890
Stage testing job url: https://qe-private-deck-ci.apps.master.ci.devcluster.openshift.com/view/gs/qe-private-deck/logs/...
```

### Run image consistency check

Run the image consistency check Prow job for a given release payload and merge request ID (MR) via `-m`/`--mr-id`.

The [shipment MR title](../docs/IMAGE_CONSISTENCY_CHECK.md#fetching-shipment-data) must start with `Shipment for 4.19.1` or `Shipment for OCP 4.19.1`, optionally preceded by `Draft: `. The optional `OCP` is case-insensitive.

```console
$ job run_image_consistency_check -p quay.io/openshift-release-dev/ocp-release:4.19.1-x86_64 -m 189
Image consistency check job id: a1b2c3d4-e5f6-7890-abcd-ef1234567890
Image consistency check job url: https://qe-private-deck-ci.apps.master.ci.devcluster.openshift.com/view/gs/qe-private-deck/logs/...
```

### Debug failure job
- `Error code: 500, reason: Internal Server Error`
This error indicates the input job name doesn't exist, you need to input an exist one. 
For example, this `periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14` doesn't exist anymore in fact, you need to find the correct job full name by searching the key words `gcp-ipi-disconnected-private` in the corresponding job file: https://github.com/openshift/release/blob/main/ci-operator/jobs/openshift/openshift-tests-private/openshift-openshift-tests-private-release-4.10-periodics.yaml 

```console
$job run periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14 --payload quay.io/openshift-release-dev/ocp-release:4.11.0-assembly.art6883.2
Debug mode is off
{'job_execution_type': '1', 'pod_spec_options': {'envs': {'RELEASE_IMAGE_LATEST': 'quay.io/openshift-release-dev/ocp-release:4.11.0-assembly.art6883.2'}}}
https://gangway-ci.apps.master.ci.devcluster.openshift.com/v1/executions/periodic-ci-openshift-openshift-tests-private-release-4.11-amd64-nightly-4.11-upgrade-from-stable-4.10-gcp-ipi-disconnected-private-p2-f14
Error code: 500, reason: Internal Server Error
```
