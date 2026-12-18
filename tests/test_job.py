import os
import unittest
from unittest.mock import patch

from prow.job.job import Jobs


class TestJobValidation(unittest.TestCase):
    """Test validation functions in Jobs class"""

    def setUp(self):
        """Set up test fixtures"""
        self.jobs = Jobs()

    def test_valid_payload_url(self):
        """Test validation of valid payload URLs"""
        valid_urls = [
            "quay.io/openshift-release-dev/ocp-release:4.19.1-x86_64",
            "quay.io/openshift-release-dev/ocp-release:4.18.25-x86_64",
            "quay.io/openshift-release-dev/ocp-release:4.20.0-x86_64",
            "quay.io/openshift-release-dev/ocp-release:4.19.1-rc.0-x86_64",
        ]
        for url in valid_urls:
            with self.subTest(url=url):
                self.assertTrue(
                    self.jobs._is_valid_payload_url(url),
                    f"Expected {url} to be valid"
                )

    def test_invalid_payload_url(self):
        """Test validation of invalid payload URLs"""
        invalid_urls = [
            # Wrong architecture
            "quay.io/openshift-release-dev/ocp-release:4.19.1-aarch64",
            "quay.io/openshift-release-dev/ocp-release:4.19.1-ppc64le",
            # Wrong registry
            "docker.io/openshift-release-dev/ocp-release:4.19.1-x86_64",
            # Missing architecture
            "quay.io/openshift-release-dev/ocp-release:4.19.1",
            # Invalid version format
            "quay.io/openshift-release-dev/ocp-release:4.19-x86_64",
            "quay.io/openshift-release-dev/ocp-release:invalid-x86_64",
            # Empty or malformed
            "",
            "not-a-url",
        ]
        for url in invalid_urls:
            with self.subTest(url=url):
                self.assertFalse(
                    self.jobs._is_valid_payload_url(url),
                    f"Expected {url} to be invalid"
                )

    def test_valid_mr_id(self):
        """Test validation of valid merge request IDs"""
        valid_ids = [1, 100, 999999, 12345]
        for mr_id in valid_ids:
            with self.subTest(mr_id=mr_id):
                self.assertTrue(
                    self.jobs._is_valid_mr_id(mr_id),
                    f"Expected {mr_id} to be valid"
                )

    def test_invalid_mr_id(self):
        """Test validation of invalid merge request IDs"""
        invalid_ids = [0, -1, -100]
        for mr_id in invalid_ids:
            with self.subTest(mr_id=mr_id):
                self.assertFalse(
                    self.jobs._is_valid_mr_id(mr_id),
                    f"Expected {mr_id} to be invalid"
                )

    def test_run_image_consistency_check_invalid_payload(self):
        """Test that run_image_consistency_check raises exception for invalid payload URL"""
        with self.assertRaises(Exception) as context:
            self.jobs.run_image_consistency_check(
                payload_url="invalid-url",
                mr_id=12345
            )
        self.assertIn("Invalid payload URL", str(context.exception))

    def test_run_image_consistency_check_invalid_mr_id(self):
        """Test that run_image_consistency_check raises exception for invalid MR ID"""
        with self.assertRaises(Exception) as context:
            self.jobs.run_image_consistency_check(
                payload_url="quay.io/openshift-release-dev/ocp-release:4.19.1-x86_64",
                mr_id=-1
            )
        self.assertIn("Invalid merge request ID", str(context.exception))

    def test_run_stage_testing_invalid_payload(self):
        """Test that run_stage_testing raises exception for invalid payload URL"""
        with self.assertRaises(Exception) as context:
            self.jobs.run_stage_testing(
                payload_url="invalid-url"
            )
        self.assertIn("Invalid payload URL", str(context.exception))

    def test_get_minor_release_from_payload_url(self):
        """Test extraction of minor release from payload URL"""
        test_cases = [
            ("quay.io/openshift-release-dev/ocp-release:4.19.1-x86_64", "4.19"),
            ("quay.io/openshift-release-dev/ocp-release:4.18.25-x86_64", "4.18"),
            ("quay.io/openshift-release-dev/ocp-release:4.20.0-rc.1-x86_64", "4.20"),
        ]
        for payload_url, expected_minor in test_cases:
            with self.subTest(payload_url=payload_url):
                result = self.jobs._get_minor_release_from_payload_url(payload_url)
                self.assertEqual(result, expected_minor)


class TestProwJobResults(unittest.TestCase):
    def setUp(self):
        self.jobs = Jobs()
        self.get = self.enterContext(patch("requests.Session.get"))
        self.save = self.enterContext(patch.object(self.jobs, "save_job_data"))
        self.enterContext(patch.dict(os.environ, APITOKEN="test-token"))
        self.execution = {
            "id": "job-id",
            "job_name": "periodic-ci-example",
            "job_status": "SUCCESS",
            "job_url": "https://example.com/logs/periodic-ci-example/123",
            "create_time": "2026-12-18T00:24:45Z",
            "completion_time": "2026-12-18T03:04:31Z",
        }
        self.get.return_value.status_code = 200
        self.get.return_value.json.return_value = self.execution

    def test_authenticated_gangway_lookup(self):
        result = self.jobs.get_job_results(" job-id ", upgrade_to="target")
        self.get.assert_called_once_with(
            url="https://gangway-ci.apps.master.ci.devcluster.openshift.com/v1/executions/job-id",
            headers={"Authorization": "Bearer test-token"},
            timeout=Jobs.REQUEST_TIMEOUT,
        )
        self.assertEqual(result, {
            "jobName": "periodic-ci-example",
            "payload": None,
            "upgrade_from": None,
            "upgrade_to": "target",
            "jobStartTime": "2026-12-18T00:24:45Z",
            "jobID": "job-id",
            "jobURL": self.execution["job_url"],
            "jobState": "success",
            "jobCompletionTime": "2026-12-18T03:04:31Z",
        })
        self.save.assert_called_once_with(result)

    def test_invalid_job_id_stops_lookup_before_request(self):
        for job_id in (None, "", "   ", "../executions", "job?id=1", "job#fragment", "job%2Fid", "job id"):
            for poll in (False, True):
                with self.subTest(job_id=job_id, poll=poll):
                    with self.assertRaisesRegex(ValueError, "Invalid Prow job ID"):
                        self.jobs.get_job_results(job_id, poll=poll)
        self.get.assert_not_called()
        self.save.assert_not_called()

    def test_uuid_and_legacy_numeric_job_ids(self):
        for job_id in ("6ff1c24b-7a5d-40c2-94ce-b506d81856c2", "2133720086895136768"):
            with self.subTest(job_id=job_id):
                self.execution["id"] = job_id
                result = self.jobs.get_job_results(f" {job_id} ")
                self.assertEqual(result["jobID"], job_id)
                self.assertEqual(self.get.call_args.kwargs["url"], self.jobs.gangway_url + job_id)

    def test_missing_token_stops_lookup_before_request(self):
        del os.environ["APITOKEN"]
        with self.assertRaisesRegex(RuntimeError, "APITOKEN"):
            self.jobs.get_job_results("job-id")
        self.get.assert_not_called()
        self.save.assert_not_called()

    @patch("prow.job.job.time.sleep")
    def test_poll_waits_for_url_without_marking_job_complete(self, sleep):
        self.get.return_value.json.side_effect = [
            {"id": "job-id", "job_name": "periodic-ci-example", "job_status": "TRIGGERED"},
            {**self.execution, "job_status": "PENDING", "completion_time": None},
        ]
        result = self.jobs.get_job_results("job-id", poll=True)
        sleep.assert_called_once_with(self.jobs.POLL_INTERVAL_SECONDS)
        self.assertEqual(result["jobState"], "pending")
        self.assertEqual(result["jobURL"], self.execution["job_url"])
        self.assertNotIn("jobCompletionTime", result)

    def test_unsuccessful_job_states(self):
        for state in ("FAILURE", "ABORTED", "ERROR"):
            with self.subTest(state=state):
                self.execution["job_status"] = state
                result = self.jobs.get_job_results("job-id")
                self.assertEqual(result["jobState"], state.lower())
                self.assertEqual(result["jobCompletionTime"], self.execution["completion_time"])

    def test_http_errors_do_not_save_results(self):
        for code, reason in ((403, "Forbidden"), (404, "Not Found")):
            with self.subTest(code=code):
                self.get.return_value.status_code = code
                self.get.return_value.reason = reason
                self.assertIsNone(self.jobs.get_job_results("job-id"))
        self.get.return_value.json.assert_not_called()
        self.save.assert_not_called()

    def test_mismatched_execution_does_not_save_results(self):
        self.execution["id"] = "other-id"
        self.assertIsNone(self.jobs.get_job_results("job-id"))
        self.save.assert_not_called()
