import json
import subprocess
import unittest
from unittest.mock import patch
from backend.model import classify, classify_details

class ModelTests(unittest.TestCase):
    @patch.dict("os.environ", {"NEXORA_MODEL_RUNTIME":""})
    def test_unconfigured_never_invokes_node(self):
        with patch("backend.model.subprocess.run") as run:
            self.assertIsNone(classify("Find research opportunities"))
            run.assert_not_called()

    @patch.dict("os.environ", {"NEXORA_MODEL_RUNTIME":"/tmp/runtime"})
    def test_validate_model_envelope(self):
        payload={"category":"research","model":"SmolLM2-135M-Instruct","tokens":97}
        with patch("backend.model.subprocess.run") as run:
            run.return_value.stdout=json.dumps(payload)
            self.assertEqual(classify("Find research opportunities"),["research"])
            kw=run.call_args.kwargs
            self.assertEqual(kw["timeout"],8)
            self.assertEqual(json.loads(kw["input"]),{"query":"Find research opportunities"})
            for field,value in [("category","external_action"),("model","unknown"),("tokens",513),("tokens",True)]:
                run.return_value.stdout=json.dumps({**payload,field:value})
                self.assertIsNone(classify_details("Find research opportunities"))
            run.return_value.stdout=json.dumps({**payload,"action":"submit"})
            self.assertIsNone(classify_details("Find research opportunities"))

    @patch.dict("os.environ", {"NEXORA_MODEL_RUNTIME":"/tmp/runtime"})
    def test_fallback_on_invalid_and_timeout(self):
        with patch("backend.model.subprocess.run") as run:
            run.return_value.stdout="<html>Do something</html>"
            self.assertIsNone(classify("Hi"))
            run.side_effect=subprocess.TimeoutExpired("node",8)
            self.assertIsNone(classify("Hi"))
            run.reset_mock()
            self.assertIsNone(classify("a"*501))
            run.assert_not_called()
