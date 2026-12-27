import importlib.util
from pathlib import Path
import unittest
spec = importlib.util.spec_from_file_location("guard", Path(__file__).resolve().parents[1]/"scripts/device_guard.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
class GuardTests(unittest.TestCase):
    def test_model(self):
        self.assertTrue(guard.parse_dfu("MODE: DFU\nPRODUCT: iPad4,2\nMODEL: j72ap\n"))
        for text in ("MODE: DFU\nPRODUCT: iPad4,1\nMODEL: j71ap\n",
                     "MODE: Recovery\nPRODUCT: iPad4,2\nMODEL: j72ap\n", "MODE: DFU\n"):
            with self.assertRaises(ValueError): guard.parse_dfu(text)
    def test_plan(self):
        state = {"device_id": "1"}
        live = {"1":{"build":"16H88"}, "2":{}}
        self.assertEqual(guard.plan_from_state(state, live, lambda *_:[3,4]), "3/4")
        for pair in ([1,3],[2,4],[3,3],[3]):
            with self.assertRaises(ValueError):
                guard.plan_from_state(state, live, lambda *_,p=pair:p)
        with self.assertRaises(ValueError):
            guard.plan_from_state(state, None, lambda *_:[3,4])
        with self.assertRaises(ValueError):
            guard.plan_from_state(state, {"1":{"build":"other"}}, lambda *_:[3,4])
    def test_occupied_and_identity(self):
        live = {"1":{"build":"16H88"}, "2":{}, "3":{}}
        with self.assertRaises(ValueError):
            guard.plan_from_state({"device_id":"1"}, live, lambda *_:[3,4])
        with self.assertRaises(ValueError):
            guard.plan_from_state({}, live, lambda *_:[4,5])
if __name__ == "__main__": unittest.main()
