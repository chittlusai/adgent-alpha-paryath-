"""
Comprehensive automated tests for Smart Coding Assistant — Persistent AI Overlay.
"""

from __future__ import annotations

import os
import sys
import threading
import time
import unittest
from unittest.mock import patch

import customtkinter as ctk
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import smart_coding_overlay as sco  # noqa: E402
import vision_agent  # noqa: E402


def _make_sample_image(seed_text: str = "Two Sum", bg=(20, 24, 30), extra_box=None) -> Image.Image:
    img = Image.new("RGB", (640, 400), bg)
    draw = ImageDraw.Draw(img)
    # Draw distinct structural blocks resembling problem pane + code editor pane
    draw.rectangle((20, 20, 300, 380), fill=(35, 40, 48), outline=(90, 140, 110))
    draw.rectangle((320, 20, 620, 380), fill=(15, 22, 18), outline=(0, 200, 90))
    # Vary pattern deterministically by seed_text
    h = sum(ord(c) * (idx + 1) for idx, c in enumerate(seed_text))
    for i in range(6):
        y = 45 + i * 40
        w = 80 + ((h + i * 37) % 150)
        draw.rectangle((36, y, 36 + w, y + 14), fill=(210, 225, 215))
    if extra_box:
        draw.rectangle(extra_box, fill=(0, 255, 102))
    return img


class FakeBackend:
    """Deterministic fake AntigravityBackend for offline testing."""

    def __init__(self):
        self.provider = "openrouter"
        self.client = "FAKE_ONLINE"
        self.raw_keys = ["sk-or-fake-1"]
        self.calls: list[dict] = []
        self.responses: list[str] = []
        self.fail_sequence: list[Exception | str] = []

    def queue_json(self, payload: dict):
        import json
        self.responses.append(json.dumps(payload))

    def _openrouter_call(self, prompt, sys_inst="", image=None, images=None, temperature=0.1, preferred_model=None, max_tokens=None):
        self.calls.append({"prompt": prompt, "has_image": image is not None, "max_tokens": max_tokens})
        if self.fail_sequence:
            nxt = self.fail_sequence.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt
        if not self.responses:
            raise RuntimeError("No queued fake response")
        return self.responses.pop(0)


class TestLocalVisionAndSyntax(unittest.TestCase):
    def test_identical_and_micro_change_fingerprints(self):
        img1 = _make_sample_image("Two Sum")
        img2 = img1.copy()
        fp1 = sco.compute_image_fingerprint(img1)
        fp2 = sco.compute_image_fingerprint(img2)
        diff_same = sco.compare_fingerprints(fp1, fp2)
        self.assertEqual(diff_same.change_level, "NONE")

        # Simulate a tiny 1x12 blinking cursor change (should stay NONE)
        img_cursor = img1.copy()
        draw = ImageDraw.Draw(img_cursor)
        draw.rectangle((340, 80, 341, 92), fill=(255, 255, 255))
        fp_cursor = sco.compute_image_fingerprint(img_cursor)
        diff_cursor = sco.compare_fingerprints(fp1, fp_cursor)
        self.assertEqual(diff_cursor.change_level, "NONE")

        # Simulate real editor code edit block
        img_edit = _make_sample_image("Two Sum", extra_box=(340, 120, 560, 210))
        fp_edit = sco.compute_image_fingerprint(img_edit)
        diff_edit = sco.compare_fingerprints(fp1, fp_edit)
        self.assertIn(diff_edit.change_level, ("MINOR_EDIT", "MAJOR_CHANGE"))

        # Simulate totally different question screen
        img_new = _make_sample_image("Binary Tree Level Order Traversal", bg=(50, 30, 30), extra_box=(40, 40, 280, 340))
        fp_new = sco.compute_image_fingerprint(img_new)
        diff_new = sco.compare_fingerprints(fp1, fp_new)
        self.assertEqual(diff_new.change_level, "MAJOR_CHANGE")

    def test_uniform_blank_image_detected(self):
        blank = Image.new("RGB", (640, 400), (10, 10, 10))
        fp = sco.compute_image_fingerprint(blank)
        self.assertTrue(fp.is_uniform)

    def test_mask_overlay_region_excludes_self(self):
        base = Image.new("RGB", (400, 300), (255, 255, 255))
        masked = sco.mask_overlay_region(base, (0, 0, 400, 300), (100, 100, 200, 200))
        self.assertEqual(base.getpixel((150, 150)), (255, 255, 255))  # original untouched
        self.assertNotEqual(masked.getpixel((150, 150)), (255, 255, 255))
        self.assertEqual(masked.getpixel((20, 20)), (255, 255, 255))

    def test_language_normalization_and_syntax_checks(self):
        self.assertEqual(sco.normalize_language("python 3"), "Python")
        self.assertEqual(sco.normalize_language("cpp"), "C++")
        self.assertEqual(sco.normalize_language("gcc"), "C")
        self.assertEqual(sco.normalize_language("node.js"), "JavaScript")
        self.assertEqual(sco.normalize_language("PostgreSQL"), "SQL")
        self.assertEqual(sco.normalize_language("Java 17"), "Java")

        ok_py, _ = sco.verify_code_syntax_locally("def add(a, b):\n    return a + b\n", "Python")
        self.assertTrue(ok_py)
        bad_py, _ = sco.verify_code_syntax_locally("def add(a, b)\n    return a + b\n", "Python")
        self.assertFalse(bad_py)

        # Brace inside string literal must not trigger false unbalanced error
        ok_cpp, _ = sco.verify_code_syntax_locally('int main() { const char* s = "{"; return 0; }', "C++")
        self.assertTrue(ok_cpp)
        bad_java, _ = sco.verify_code_syntax_locally("class Main { void f() { }", "Java")
        self.assertFalse(bad_java)

        ok_sql, _ = sco.verify_code_syntax_locally("SELECT id, name FROM users WHERE active = 1;", "SQL")
        self.assertTrue(ok_sql)
        bad_sql, _ = sco.verify_code_syntax_locally("not a query at all", "SQL")
        self.assertFalse(bad_sql)

        sample_cases = [{"input": "2 3", "output": "5", "explanation": ""}]
        ok_good, res_good, sum_good = sco.verify_python_samples_locally(
            "a, b = map(int, input().split())\nprint(a + b)\n", sample_cases, io_style="stdin_stdout"
        )
        self.assertTrue(ok_good)
        self.assertIn("1/1", sum_good)

        ok_bad, res_bad, _ = sco.verify_python_samples_locally(
            "a, b = map(int, input().split())\nprint(a - b)\n", sample_cases, io_style="stdin_stdout"
        )
        self.assertFalse(ok_bad)
        self.assertFalse(res_bad[0]["passed"])

    def test_question_similarity(self):
        q1 = sco.ExtractedQuestionContext(
            has_programming_question=True,
            question_title="1. Two Sum",
            problem_statement="Given an array of integers nums and an integer target, return indices of the two numbers.",
        )
        q1_same = sco.ExtractedQuestionContext(
            has_programming_question=True,
            question_title="Two Sum",
            problem_statement="Given an array of integers nums and integer target, return indices of two numbers.",
        )
        q2 = sco.ExtractedQuestionContext(
            has_programming_question=True,
            question_title="20. Valid Parentheses",
            problem_statement="Given a string s containing just the characters '(', ')', '{', '}', '[' and ']', determine if the input string is valid.",
        )
        self.assertTrue(sco.is_same_question(q1, q1_same))
        self.assertFalse(sco.is_same_question(q1, q2))


class TestCodingSessionEngineScenarios(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.analyzer = sco.SmartCodingAnalyzer(lambda: self.backend)
        self.engine = sco.CodingSessionEngine(self.analyzer)

    def _queue_two_sum_extract(self, existing_code="def twoSum(nums, target):\n    pass"):
        self.backend.queue_json({
            "has_programming_question": True,
            "question_title": "Two Sum",
            "problem_statement": "Given an array nums and target, return indices of two numbers adding up to target.",
            "input_format": "nums list, target int",
            "output_format": "list of two indices",
            "constraints": "2 <= nums.length <= 10^4",
            "sample_test_cases": [{"input": "[2,7,11,15], 9", "output": "[0,1]", "explanation": "2+7=9"}],
            "detected_language": "Python",
            "existing_code": existing_code,
            "io_style": "leetcode_method",
            "context_summary": "Find two indices summing to target.",
        })

    def _queue_two_sum_solution(self, lang="Python"):
        self.backend.queue_json({
            "code": "def twoSum(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i\n",
            "io_handling": "LeetCode function signature",
            "time_complexity": "O(n)",
            "space_complexity": "O(n)",
            "edge_cases": ["Duplicate elements", "Negative numbers"],
            "explanation": "Single-pass hash map lookup.",
            "sample_validation": [{"case": "1", "input": "[2,7,11,15], 9", "expected_output": "[0,1]", "traced_output": "[0,1]", "passed": True}],
        })

    def test_scenario_c_a_b_d_and_cache_flow(self):
        img_q1 = _make_sample_image("Two Sum")

        # 1. Scenario C — New Question
        self._queue_two_sum_extract()
        self._queue_two_sum_solution()
        out1 = self.engine.process_screenshot(img_q1, selected_language="Auto-Detect")
        self.assertEqual(out1.scenario, "C_NEW_QUESTION")
        self.assertEqual(out1.effective_language, "Python")
        self.assertEqual(out1.api_calls_made, 2)
        self.assertTrue(out1.solution.syntax_valid)
        self.assertEqual(len(self.backend.calls), 2)

        # 2. Identical Screenshot -> Skipped locally (0 API calls)
        out_skip = self.engine.process_screenshot(img_q1.copy(), selected_language="Auto-Detect")
        self.assertEqual(out_skip.scenario, "SKIPPED_UNCHANGED")
        self.assertEqual(out_skip.api_calls_made, 0)
        self.assertEqual(len(self.backend.calls), 2)

        # 3. Scenario A — Visual scroll/hover change, same question & same code -> 0 generation calls
        img_q1_scrolled = _make_sample_image("Two Sum", extra_box=(40, 300, 260, 355))
        self._queue_two_sum_extract(existing_code="def twoSum(nums, target):\n    pass  ")
        out_a = self.engine.process_screenshot(img_q1_scrolled, selected_language="Auto-Detect")
        self.assertEqual(out_a.scenario, "A_SAME_QUESTION_SAME_CODE")
        self.assertEqual(out_a.api_calls_made, 1)
        self.assertTrue(out_a.from_cache)
        self.assertEqual(out_a.solution.code, out1.solution.code)

        # 4. Scenario B — Same question, modified code -> analyzes update without replacing full solution
        img_q1_edit = _make_sample_image("Two Sum", extra_box=(340, 110, 580, 220))
        self._queue_two_sum_extract(existing_code="def twoSum(nums, target):\n    for i in range(len(nums)):\n        return [i, i]")
        self.backend.queue_json({
            "status": "BUGS_FOUND",
            "summary": "Loop returns [i, i] immediately without checking target sum.",
            "issues": ["Uses same index twice", "Missing complement lookup"],
            "corrections": "Store visited values in a dict `seen` and check `target - nums[i] in seen`.",
            "corrected_code": "def twoSum(nums, target):\n    seen = {}\n    for i, v in enumerate(nums):\n        if target - v in seen:\n            return [seen[target - v], i]\n        seen[v] = i",
            "sample_validation": [{"case": "1", "input": "[2,7,11,15], 9", "expected_output": "[0,1]", "traced_output": "[0,1]", "passed": True}],
        })
        out_b = self.engine.process_screenshot(img_q1_edit, selected_language="Auto-Detect")
        self.assertEqual(out_b.scenario, "B_MODIFIED_CODE")
        self.assertEqual(out_b.api_calls_made, 2)
        self.assertEqual(out_b.change_analysis.status, "BUGS_FOUND")
        self.assertEqual(out_b.solution.code, out1.solution.code)  # Full solution retained!

        # 5. Scenario C — New Question resets previous question context
        img_q2 = _make_sample_image("Valid Parentheses", bg=(45, 25, 35), extra_box=(30, 30, 280, 350))
        self.backend.queue_json({
            "has_programming_question": True,
            "question_title": "Valid Parentheses",
            "problem_statement": "Given a string s containing brackets, determine if the input string is valid.",
            "input_format": "string s",
            "output_format": "boolean",
            "constraints": "1 <= s.length <= 10^4",
            "sample_test_cases": [{"input": "()", "output": "true", "explanation": ""}],
            "detected_language": "C++",
            "existing_code": "",
            "io_style": "leetcode_method",
            "context_summary": "Stack validation.",
        })
        self.backend.queue_json({
            "code": "bool isValid(string s) { return true; }",
            "io_handling": "LeetCode method",
            "time_complexity": "O(n)",
            "space_complexity": "O(n)",
            "edge_cases": ["Odd length string"],
            "explanation": "Use stack.",
            "sample_validation": [],
        })
        out_c2 = self.engine.process_screenshot(img_q2, selected_language="Auto-Detect")
        self.assertEqual(out_c2.scenario, "C_NEW_QUESTION")
        self.assertEqual(out_c2.effective_language, "C++")
        self.assertIsNone(self.engine.session_cache.last_change_analysis)

        # 6. Switch back to Question 1 -> AnswerCache Hit (0 generation API calls!)
        self._queue_two_sum_extract()
        out_cache_hit = self.engine.process_screenshot(img_q1, selected_language="Python")
        self.assertEqual(out_cache_hit.scenario, "C_CACHE_HIT")
        self.assertTrue(out_cache_hit.from_cache)
        self.assertEqual(out_cache_hit.api_calls_made, 1)

        # 7. Scenario D — No programming question detected -> remains idle
        img_desktop = _make_sample_image("YouTube Home Page", bg=(70, 70, 80), extra_box=(100, 100, 500, 300))
        self.backend.queue_json({
            "has_programming_question": False,
            "question_title": "",
            "problem_statement": "",
            "detected_language": "Unknown",
            "existing_code": "",
        })
        out_d = self.engine.process_screenshot(img_desktop, selected_language="Auto-Detect")
        self.assertEqual(out_d.scenario, "D_NO_QUESTION")
        self.assertEqual(out_d.api_calls_made, 1)

    def test_retry_on_transient_error_and_no_retry_on_permanent(self):
        img = _make_sample_image("Retry Test")
        self.backend.fail_sequence = [RuntimeError("HTTP 503 UNAVAILABLE")]
        self._queue_two_sum_extract()
        self._queue_two_sum_solution()

        with patch("smart_coding_overlay.time.sleep", return_value=None):
            out = self.engine.process_screenshot(img, selected_language="Python")
        self.assertEqual(out.scenario, "C_NEW_QUESTION")

        # Permanent error must raise immediately without retrying
        self.backend.calls.clear()
        self.backend.fail_sequence = [RuntimeError("API_KEY_INVALID 401")]
        with self.assertRaises(RuntimeError):
            self.engine.process_screenshot(_make_sample_image("Permanent Fail", bg=(80, 10, 10)), selected_language="Python")
        self.assertEqual(len(self.backend.calls), 1)

    def test_single_flight_prevents_concurrent_analysis(self):
        started = threading.Event()
        release = threading.Event()

        def slow_extract(*args, **kwargs):
            started.set()
            release.wait(timeout=2.0)
            return sco.ExtractedQuestionContext(has_programming_question=False)

        with patch.object(self.analyzer, "extract_question_and_code", side_effect=slow_extract):
            t = threading.Thread(
                target=self.engine.process_screenshot,
                args=(_make_sample_image("Concurrent"), "Python"),
            )
            t.start()
            self.assertTrue(started.wait(timeout=1.0))
            busy_out = self.engine.process_screenshot(_make_sample_image("Concurrent2"), "Python")
            self.assertEqual(busy_out.scenario, "SKIPPED_BUSY")
            release.set()
            t.join(timeout=2.0)


class TestComplianceGuard(unittest.TestCase):
    def test_detects_restricted_apps_and_allows_practice(self):
        guard = sco.AssessmentComplianceGuard()
        self.assertFalse(guard.check_text_restrictions("Exam", "SafeExamBrowser.exe").allowed)
        self.assertFalse(guard.check_text_restrictions("Respondus LockDown Browser", "chrome.exe").allowed)
        self.assertFalse(guard.check_text_restrictions("Proctored Assessment Session", "msedge.exe").allowed)

        # Normal coding practice environments must remain allowed
        self.assertTrue(guard.check_text_restrictions("1. Two Sum - LeetCode - Google Chrome", "chrome.exe").allowed)
        self.assertTrue(guard.check_text_restrictions("solution.py - Visual Studio Code", "Code.exe").allowed)
        self.assertTrue(guard.check_text_restrictions("Agent Prayath v4.2", "python.exe").allowed)

        # System lock disables assistant
        locked_guard = sco.AssessmentComplianceGuard(system_lock_checker=lambda: True)
        self.assertFalse(locked_guard.check_environment().allowed)


class FakeApp:
    def __init__(self):
        self.backend = FakeBackend()
        self.session = {"role": "student"}
        self.is_system_locked = False
        self.smart_coding_overlay = None


class TestOverlayWidgetLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ctk.CTk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.update()
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.fake_app = FakeApp()

    def tearDown(self):
        try:
            if self.fake_app.smart_coding_overlay:
                self.fake_app.smart_coding_overlay.close_overlay()
        except Exception:
            pass
        try:
            self.root.update()
        except Exception:
            pass

    def test_overlay_controls_opacity_minimize_maximize_and_close(self):
        overlay = sco.SmartCodingOverlay(self.root)
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        overlay.update()

        self.assertEqual(int(overlay.attributes("-topmost")), 1)
        self.assertEqual(overlay.interval_var.get(), "33s")
        self.assertEqual(overlay._get_interval_ms(), 33000)
        self.assertTrue(overlay.auto_untouchable_var.get())

        # Opacity slider bounds 20% to 100% + auto-untouchable below 85% on release
        overlay._on_opacity_changed(20)
        self.assertAlmostEqual(float(overlay.attributes("-alpha")), 0.20, places=2)
        self.assertEqual(overlay.lbl_opacity.cget("text"), "20%")
        overlay._on_opacity_release()
        self.assertTrue(overlay.is_click_through)

        overlay._on_opacity_changed(100)
        self.assertAlmostEqual(float(overlay.attributes("-alpha")), 1.00, places=2)
        overlay._on_opacity_release()
        self.assertFalse(overlay.is_click_through)

        # Minimize & restore
        overlay.toggle_minimize()
        self.assertTrue(overlay.is_minimized)
        overlay.toggle_minimize()
        self.assertFalse(overlay.is_minimized)

        # Maximize & restore
        overlay.toggle_maximize()
        self.assertTrue(overlay.is_maximized)
        overlay.toggle_maximize()
        self.assertFalse(overlay.is_maximized)

        # Consent gate prevents start without explicit consent
        with patch.object(sco, "CaptureConsentModal") as mock_modal:
            overlay.start_analysis_session()
            self.assertTrue(mock_modal.called)
            self.assertFalse(overlay.is_session_active)

        # Grant consent and test pause/stop/close
        overlay.has_capture_consent = True
        with patch.object(overlay, "_run_capture_cycle"):
            overlay.start_analysis_session()
            self.assertTrue(overlay.is_session_active)
            self.assertFalse(overlay.is_paused)

            overlay.toggle_pause()
            self.assertTrue(overlay.is_paused)

            overlay.revoke_consent()
            self.assertFalse(overlay.has_capture_consent)
            self.assertFalse(overlay.is_session_active)

        # Copy code check
        overlay.engine.session_cache.prev_solution = sco.GeneratedSolution(
            language="Python", code="print(42)"
        )
        overlay.copy_current_code()
        self.assertEqual(overlay.clipboard_get().strip(), "print(42)")

        # Close cleans up temporary caches
        overlay.close_overlay()
        self.assertTrue(overlay._destroyed)
        self.assertIsNone(overlay.engine.session_cache.prev_solution)
        self.assertIsNone(self.fake_app.smart_coding_overlay)

    def test_overlay_ui_scenarios_compliance_and_click_through(self):
        overlay = sco.SmartCodingOverlay(self.root)
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        overlay.update()

        # Render Scenario C outcome
        q = sco.ExtractedQuestionContext(
            has_programming_question=True,
            question_title="Two Sum",
            problem_statement="Find two indices adding up to target.",
            input_format="Array and target",
            output_format="Two indices",
            constraints="n <= 10^4",
            sample_test_cases=[{"input": "[2,7], 9", "output": "[0,1]", "explanation": "2+7=9"}],
            detected_language="Python",
            existing_code="def twoSum(nums, target):\n    pass",
        )
        sol = sco.GeneratedSolution(
            language="Python",
            code="def twoSum(nums, target):\n    return [0, 1]",
            time_complexity="O(n)",
            space_complexity="O(n)",
            edge_cases=["Empty list"],
            explanation="Hash map pass",
            sample_validation=[{"case": "1", "input": "[2,7], 9", "expected_output": "[0,1]", "traced_output": "[0,1]", "passed": True}],
        )
        overlay._apply_outcome(
            sco.AnalysisOutcome(
                scenario="C_NEW_QUESTION",
                question=q,
                solution=sol,
                effective_language="Python",
                status_message="Generated Python solution",
            )
        )
        self.assertEqual(overlay.lbl_question_title.cget("text"), "Two Sum")
        self.assertIn("def twoSum", overlay._get_box_text("Code"))
        self.assertIn("Hash map pass", overlay._get_box_text("Details & Tests"))
        self.assertIn("Find two indices", overlay._get_box_text("Problem"))

        # Render Scenario B outcome -> keeps Code tab active with verified solution & updates Error Strip + Review tab
        rev = sco.CodeChangeAnalysis(
            status="BUGS_FOUND",
            summary="Off-by-one bug",
            issues=["Loop stops one early"],
            corrections="Use <= instead of <",
            corrected_code="def twoSum(nums, target):\n    return [0, 1]",
        )
        overlay._apply_outcome(
            sco.AnalysisOutcome(
                scenario="B_MODIFIED_CODE",
                question=q,
                solution=sol,
                change_analysis=rev,
                effective_language="Python",
                status_message="Reviewed code change",
            )
        )
        self.assertEqual(overlay.active_tab_var.get(), "Code")
        self.assertIn("Errors Detected", overlay.lbl_error_strip.cget("text"))
        self.assertIn("Off-by-one bug", overlay._get_box_text("Review / Fix"))
        self.assertIn("def twoSum", overlay._get_box_text("Code"))

        # Click-through / Transparent-Untouchable toggle sets transparent opacity, WS_EX_TRANSPARENT|WS_EX_NOACTIVATE, & badge
        overlay.toggle_click_through()
        self.assertTrue(overlay.is_click_through)
        self.assertLess(overlay.opacity_var.get(), overlay.transparent_threshold_pct)
        self.assertIsNotNone(overlay.click_through_badge)
        if sco.Win32Helper.is_windows():
            import ctypes
            hwnd = sco.Win32Helper.get_root_hwnd(overlay)
            ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, sco.GWL_EXSTYLE)
            self.assertTrue(bool(ex_style & sco.WS_EX_TRANSPARENT))
            self.assertTrue(bool(ex_style & sco.WS_EX_NOACTIVATE))
            self.assertTrue(sco.Win32Helper.keep_topmost(overlay))
        overlay.toggle_click_through()
        self.assertFalse(overlay.is_click_through)
        self.assertGreaterEqual(overlay.opacity_var.get(), overlay.transparent_threshold_pct)
        self.assertIsNone(overlay.click_through_badge)

        # Compliance lock disables session & controls
        overlay.has_capture_consent = True
        overlay.is_session_active = True
        overlay._handle_compliance_block(
            sco.ComplianceStatus(allowed=False, reason="Safe Exam Browser detected", detected_app="SafeExamBrowser.exe")
        )
        overlay.update()
        self.assertFalse(overlay.is_session_active)
        self.assertEqual(overlay.btn_start_stop.cget("state"), "disabled")
        self.assertTrue(overlay.compliance_banner.winfo_ismapped())

        overlay.close_overlay()

    def test_auto_repair_when_local_sample_fails(self):
        backend = FakeBackend()
        analyzer = sco.SmartCodingAnalyzer(lambda: backend)
        ctx = sco.ExtractedQuestionContext(
            has_programming_question=True,
            question_title="Add Two Numbers",
            problem_statement="Print a + b",
            sample_test_cases=[{"input": "2 3", "output": "5", "explanation": ""}],
            detected_language="Python",
            io_style="stdin_stdout",
        )
        # First generated attempt subtracts instead of adding; second repaired attempt adds
        backend.queue_json({
            "code": "a, b = map(int, input().split())\nprint(a - b)",
            "time_complexity": "O(1)",
            "space_complexity": "O(1)",
            "edge_cases": [],
            "explanation": "Wrong op",
            "sample_validation": [],
        })
        backend.queue_json({
            "code": "a, b = map(int, input().split())\nprint(a + b)",
            "time_complexity": "O(1)",
            "space_complexity": "O(1)",
            "edge_cases": [],
            "explanation": "Fixed addition",
            "sample_validation": [],
        })
        sol = analyzer.generate_solution(ctx, "Python", image=_make_sample_image("Add"))
        self.assertEqual(len(backend.calls), 2)
        self.assertIn("a + b", sol.code)
        self.assertIn("1/1", sol.local_test_summary)
        self.assertTrue(sol.syntax_valid)

    def test_vision_agent_integration_hooks(self):
        self.assertTrue(hasattr(vision_agent.AutoCoderApp, "_open_smart_coding_overlay"))
        self.assertTrue(hasattr(vision_agent.AutoCoderApp, "_save_overlay_api_key"))
        self.assertIsNotNone(vision_agent.SmartCodingOverlay)
        self.assertIn("gemini-3-flash-preview", vision_agent.GEMINI_MODELS_PRIORITY)

    def test_gemini_aq_key_and_rest_fallback_linking(self):
        with patch.object(vision_agent, "_genai", None):
            backend = vision_agent.AntigravityBackend(' "AQ.Ab8R_fake_key_123" ')
            self.assertEqual(backend.provider, "gemini")
            self.assertEqual(backend._get_current_key(), "AQ.Ab8R_fake_key_123")
            self.assertEqual(backend.client, "GEMINI_REST_ONLINE")

            analyzer = sco.SmartCodingAnalyzer(lambda: backend)
            fake_json = '{"has_programming_question": false, "question_title": "", "problem_statement": ""}'
            with patch.object(backend, "_check_campus_lock_cached", return_value=None), \
                 patch.object(backend, "_gemini_rest_generate", return_value=type("R", (), {"text": fake_json})()) as mock_rest:
                ctx = analyzer.extract_question_and_code(_make_sample_image("REST Fallback Test"))
                self.assertFalse(ctx.has_programming_question)
                self.assertTrue(mock_rest.called)

    def test_autocoder_app_launches_and_closes_overlay(self):
        session = {
            "role": "student",
            "name": "Test User",
            "roll": "TEST001",
            "api_key": "sk-or-test-key",
            "startup_mode": "AI_MODULE",
        }
        with patch.object(vision_agent.AutoCoderApp, "_start_heartbeat", return_value=None), \
             patch.object(vision_agent.AutoCoderApp, "_check_system_lock_status", return_value=None), \
             patch.object(vision_agent.AutoCoderApp, "_check_and_display_broadcast", return_value=None), \
             patch.object(vision_agent.AutoCoderApp, "_start_emergency_listener", return_value=None), \
             patch.object(vision_agent.AutoCoderApp, "_refresh_update_history_table", return_value=None), \
             patch.object(vision_agent.AutoCoderApp, "_refresh_update_telemetry", return_value=None), \
             patch.object(vision_agent, "get_user_groups", return_value={}), \
             patch.object(vision_agent, "_firebase_request", return_value=None), \
             patch.object(vision_agent, "remove_online_presence", return_value=None):
            app = vision_agent.AutoCoderApp(session)
            try:
                app.withdraw()
                app.update_idletasks()
                app._open_smart_coding_overlay()
                overlay = app.smart_coding_overlay
                self.assertIsNotNone(overlay)
                self.assertTrue(overlay.winfo_exists())
                app.update()
                app._on_app_close()
                self.assertIsNone(app.smart_coding_overlay)
                self.assertTrue(overlay._destroyed)
            finally:
                try:
                    if app.winfo_exists():
                        app.destroy()
                except Exception:
                    pass

    def test_strip_comments_and_noncode_all_languages(self):
        py_src = (
            '"""Module docstring."""\n'
            "# Leading comment\n"
            "def solve(s):\n"
            '    """Fn doc."""\n'
            "    # inline helper\n"
            "    msg = 'keep # inside string'  # trailing comment\n"
            "    return msg\n"
        )
        py_clean = sco.strip_comments_and_noncode(py_src, "Python")
        self.assertNotIn("Leading comment", py_clean)
        self.assertNotIn("trailing comment", py_clean)
        self.assertNotIn("Module docstring", py_clean)
        self.assertNotIn("Fn doc", py_clean)
        self.assertIn("keep # inside string", py_clean)
        self.assertTrue(sco.verify_code_syntax_locally(py_clean, "Python")[0])

        cpp_src = (
            "#include <iostream>\n"
            "// C++ comment\n"
            "/* block\ncomment */\n"
            "int add(int a, int b) {\n"
            '    const char* u = "http://example.com"; // url stays\n'
            "    return a + b;\n"
            "}\n"
        )
        cpp_clean = sco.strip_comments_and_noncode(cpp_src, "C++")
        self.assertIn("#include <iostream>", cpp_clean)
        self.assertIn("http://example.com", cpp_clean)
        self.assertNotIn("C++ comment", cpp_clean)
        self.assertNotIn("block", cpp_clean)
        self.assertNotIn("url stays", cpp_clean)

        sql_src = "-- top comment\nSELECT * FROM users /* block */ WHERE note != '--keep';"
        sql_clean = sco.strip_comments_and_noncode(sql_src, "SQL")
        self.assertNotIn("top comment", sql_clean)
        self.assertNotIn("block", sql_clean)
        self.assertIn("'--keep'", sql_clean)

    def test_incomplete_question_rejected_and_preserves_solution(self):
        backend = FakeBackend()
        analyzer = sco.SmartCodingAnalyzer(lambda: backend)
        engine = sco.CodingSessionEngine(analyzer)

        # First solve a complete question cleanly
        img1 = _make_sample_image("Complete Q")
        backend.queue_json({
            "has_programming_question": True,
            "is_complete_question": True,
            "question_title": "Sum Two",
            "problem_statement": "Given two integers a and b, print their sum.",
            "input_format": "Two integers a and b",
            "output_format": "Single integer sum",
            "constraints": "1 <= a, b <= 10^9",
            "sample_test_cases": [{"input": "1 2", "output": "3", "explanation": ""}],
            "detected_language": "Python",
            "existing_code": "",
            "io_style": "stdin_stdout",
            "expected_time_complexity": "O(1)",
            "edge_cases": ["Large integers"],
        })
        backend.queue_json({
            "code": "# comment should vanish\na, b = map(int, input().split())\nprint(a + b)\n",
            "time_complexity": "O(1)",
            "space_complexity": "O(1)",
            "edge_cases": ["Large integers"],
            "explanation": "Add inputs.",
            "sample_validation": [],
        })
        out1 = engine.process_screenshot(img1, selected_language="Python")
        self.assertEqual(out1.scenario, "C_NEW_QUESTION")
        self.assertNotIn("# comment should vanish", out1.solution.code)
        self.assertIn("print(a + b)", out1.solution.code)

        # Now feed a truncated/incomplete question -> must skip generation and preserve prev_solution
        img2 = _make_sample_image("Incomplete Q", bg=(40, 20, 20), extra_box=(40, 40, 300, 300))
        backend.queue_json({
            "has_programming_question": True,
            "is_complete_question": False,
            "missing_details": "Output format and constraints are cut off below the fold.",
            "question_title": "Cut Off Problem",
            "problem_statement": "Given an array of...",
            "detected_language": "Python",
        })
        calls_before = len(backend.calls)
        out2 = engine.process_screenshot(img2, selected_language="Python")
        self.assertEqual(out2.scenario, "D_INCOMPLETE_QUESTION")
        self.assertEqual(len(backend.calls), calls_before + 1)  # Extract only, NO generation call
        self.assertEqual(out2.solution.code, out1.solution.code)

    def test_independent_window_locking_visibility_and_hotkeys(self):
        main_win = ctk.CTkToplevel(self.root)
        main_win.geometry("420x320+30+30")
        main_win.update_idletasks()
        main_win.update()

        overlay = sco.SmartCodingOverlay(main_win)
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        overlay.update()

        try:
            # Independent desktop owner on Windows
            if sco.Win32Helper.is_windows():
                self.assertEqual(sco.Win32Helper.get_window_owner(overlay), 0)

            # Minimizing main window must NOT hide independent overlay
            main_win.iconify()
            main_win.update()
            overlay.update()
            self.assertEqual(overlay.winfo_viewable(), 1)
            main_win.deiconify()
            main_win.update_idletasks()
            main_win.update()
            main_geom_before = main_win.geometry()

            # Load existing code & start active countdown state
            overlay.has_capture_consent = True
            overlay.is_session_active = True
            overlay.is_paused = True
            overlay._countdown_remaining = 21
            overlay._set_box_text("Code", "print(123)")
            overlay._apply_geometry_enforced(520, 500, 140, 90)
            overlay.update()

            # Enable window lock -> preserves geometry & keeps all controls enabled
            overlay.set_position_locked(True)
            overlay.update()
            locked_geom = overlay._locked_geometry
            self.assertEqual(overlay.btn_start_stop.cget("state"), "normal")
            self.assertEqual(overlay.btn_snap_now.cget("state"), "normal")
            self.assertEqual(overlay.btn_copy_code.cget("state"), "normal")
            self.assertEqual(overlay.btn_hide.cget("state"), "normal")
            self.assertEqual(overlay.lang_menu.cget("state"), "normal")

            # Drag / minimize / maximize attempts while locked keep exact locked size & position
            overlay.toggle_minimize()
            overlay.toggle_maximize()
            fake_ev = type("E", (), {"x_root": 999, "y_root": 888})()
            overlay._start_drag(fake_ev)
            overlay._do_drag(fake_ev)
            overlay.update()
            self.assertEqual(overlay._current_logical_rect(), locked_geom)

            # Locking + click-through + F1 visibility toggle do not conflict & preserve code, timer, and main_win
            overlay.enable_click_through(keep_current_opacity=True)
            self.assertTrue(overlay.is_click_through)
            overlay.toggle_visibility()  # Hide (F1)
            overlay.update()
            self.assertFalse(overlay.is_overlay_visible)
            self.assertEqual(overlay.winfo_viewable(), 0)
            self.assertEqual(overlay._countdown_remaining, 21)
            self.assertEqual(overlay._get_box_text("Code"), "print(123)")
            self.assertEqual(main_win.geometry(), main_geom_before)

            overlay.toggle_visibility()  # Show (F1)
            overlay.update()
            self.assertTrue(overlay.is_overlay_visible)
            self.assertEqual(overlay.winfo_viewable(), 1)
            self.assertTrue(overlay.is_position_locked)
            self.assertTrue(overlay.is_click_through)
            self.assertEqual(overlay._current_logical_rect(), locked_geom)
            self.assertEqual(overlay._get_box_text("Code"), "print(123)")
            self.assertEqual(overlay._countdown_remaining, 21)
            self.assertEqual(main_win.geometry(), main_geom_before)

            # Verify active (unpaused) timer continues independently across F1 hide/show without resetting
            overlay.is_paused = False
            overlay._countdown_remaining = 18
            rem_before = overlay._countdown_remaining
            overlay.toggle_visibility()  # Hide
            overlay.update()
            self.assertFalse(overlay.is_overlay_visible)
            self.assertTrue(overlay.is_session_active)
            self.assertFalse(overlay.is_paused)
            overlay.toggle_visibility()  # Show
            overlay.update()
            self.assertTrue(overlay.is_session_active)
            self.assertFalse(overlay.is_paused)
            self.assertLessEqual(overlay._countdown_remaining, rem_before)
            self.assertGreater(overlay._countdown_remaining, 0)

            # While main_win is minimized, toggling overlay visibility (F1) must NOT restore/switch main_win
            main_win.iconify()
            main_win.update()
            overlay.toggle_visibility()  # Hide
            overlay.update()
            overlay.toggle_visibility()  # Show
            overlay.update()
            self.assertEqual(main_win.state(), "iconic")
            self.assertEqual(overlay.winfo_viewable(), 1)
        finally:
            overlay.close_overlay()
            try:
                if main_win.winfo_exists():
                    main_win.destroy()
            except Exception:
                pass

    def test_33s_countdown_f10_hotkeys_and_status_indicators(self):
        overlay = sco.SmartCodingOverlay(self.root)
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        overlay.update()

        try:
            self.assertEqual(overlay.analysis_state, "Ready")
            self.assertIn("Ready", overlay.lbl_state_badge.cget("text"))
            self.assertEqual(overlay._countdown_remaining, 33)
            self.assertEqual(overlay.lbl_countdown.cget("text"), "⏱ 33s")

            # Inactive session pauses automatic countdown
            overlay._countdown_tick()
            self.assertEqual(overlay._countdown_remaining, 33)

            # Active session counts down & resets on outcome completion; paused freezes countdown
            overlay.has_capture_consent = True
            with patch.object(overlay, "_run_capture_cycle"):
                overlay.start_analysis_session()
                self.assertEqual(overlay._countdown_remaining, 33)
                with patch.object(
                    overlay.compliance_guard,
                    "is_authorized_practice_environment",
                    return_value=sco.ComplianceStatus(allowed=True),
                ):
                    overlay._countdown_tick()
                    self.assertEqual(overlay._countdown_remaining, 32)
                    overlay.toggle_pause()
                    overlay._countdown_tick()
                    self.assertEqual(overlay._countdown_remaining, 32)

            # Status indicators: Analyzing -> Error preserves previous solution -> Completed resets countdown
            overlay.engine.session_cache.prev_solution = sco.GeneratedSolution(language="Python", code="print(7)")
            overlay._set_box_text("Code", "print(7)")
            overlay._finalize_error_ui("Simulated temporary network failure")
            self.assertEqual(overlay.analysis_state, "Error")
            self.assertIn("Error", overlay.lbl_state_badge.cget("text"))
            self.assertEqual(overlay._get_box_text("Code"), "print(7)")
            self.assertEqual(overlay._countdown_remaining, 33)

            overlay._set_analysis_state("Analyzing", "Working")
            self.assertEqual(overlay.analysis_state, "Analyzing")
            overlay._finalize_outcome_ui(
                sco.AnalysisOutcome(
                    scenario="D_NO_QUESTION",
                    status_message="No coding question detected",
                )
            )
            self.assertEqual(overlay.analysis_state, "Completed")
            self.assertEqual(overlay._countdown_remaining, 33)

            # F10 must block outside authorized coding practice environment
            with patch.object(
                overlay.compliance_guard,
                "is_authorized_practice_environment",
                return_value=sco.ComplianceStatus(allowed=False, reason="Online Assessment blocked", detected_app="chrome.exe"),
            ), patch.object(overlay, "trigger_manual_analysis") as mock_manual:
                overlay.trigger_f10_analysis()
                self.assertFalse(mock_manual.called)
                self.assertEqual(overlay.analysis_state, "Error")

            # F10 triggers manual analysis when authorized
            overlay.recheck_compliance()
            self.assertEqual(overlay.analysis_state, "Ready")
            with patch.object(
                overlay.compliance_guard,
                "is_authorized_practice_environment",
                return_value=sco.ComplianceStatus(allowed=True),
            ), patch.object(overlay, "trigger_manual_analysis") as mock_manual:
                overlay.trigger_reanalyze_shortcut()
                self.assertTrue(mock_manual.called)

            # Verify default easy non-Function shortcuts (Alt+1/2/3/4) & preset switcher
            captured_cb = {}

            class DummyListener:
                def __init__(self, on_press=None, on_release=None):
                    captured_cb["on_press"] = on_press
                    captured_cb["on_release"] = on_release
                    self.daemon = False

                def start(self):
                    pass

                def stop(self):
                    pass

            with patch.object(sco.pynput_keyboard, "Listener", DummyListener):
                overlay.set_shortcut_preset("alt_digits")
                overlay._start_global_hotkey()
                K = sco.pynput_keyboard.Key
                KC = sco.pynput_keyboard.KeyCode

                with patch.object(overlay, "_ui_call", side_effect=lambda fn: fn()), \
                     patch.object(overlay, "toggle_visibility") as mock_vis, \
                     patch.object(overlay, "trigger_reanalyze_shortcut") as mock_reanalyze, \
                     patch.object(overlay, "toggle_position_lock") as mock_lock, \
                     patch.object(overlay, "toggle_click_through") as mock_ghost:
                    # All Function keys (F1, F9, F10) are completely ignored
                    captured_cb["on_press"](K.f1)
                    captured_cb["on_press"](K.f9)
                    captured_cb["on_press"](K.f10)
                    self.assertFalse(mock_vis.called)
                    self.assertFalse(mock_reanalyze.called)
                    self.assertFalse(mock_ghost.called)

                    # Alt+1 Analyze, Alt+2 Hide, Alt+3 Lock, Alt+4 Ghost
                    captured_cb["on_press"](K.alt_l)
                    captured_cb["on_press"](KC.from_vk(0x31))
                    self.assertEqual(mock_reanalyze.call_count, 1)
                    captured_cb["on_release"](KC.from_vk(0x31))

                    captured_cb["on_press"](KC.from_vk(0x32))
                    self.assertEqual(mock_vis.call_count, 1)
                    captured_cb["on_release"](KC.from_vk(0x32))

                    captured_cb["on_press"](KC.from_vk(0x33))
                    self.assertEqual(mock_lock.call_count, 1)
                    captured_cb["on_release"](KC.from_vk(0x33))

                    captured_cb["on_press"](KC.from_vk(0x34))
                    self.assertEqual(mock_ghost.call_count, 1)
                    captured_cb["on_release"](KC.from_vk(0x34))
                    captured_cb["on_release"](K.alt_l)

                # Switch preset to arrows_2s cleanly when desired
                overlay.set_shortcut_preset("arrows_2s")
                up_down_spec = next(s for s in overlay._chord_tracker._specs if s.keys == ("up", "down"))
                self.assertEqual(up_down_spec.hold_seconds, 2.0)
                overlay.set_shortcut_preset("alt_digits")
        finally:
            overlay.close_overlay()

    def test_shortcut_chord_tracker_timing_and_combos(self):
        import time as _t
        K = sco.pynput_keyboard.Key
        KC = sco.pynput_keyboard.KeyCode

        # 1. Default Alt+1/2/3/4 easy keys work instantaneously with zero Function keys
        easy_calls = {"reanalyze": 0, "hide": 0, "lock": 0, "ghost": 0}
        easy_tracker = sco.ShortcutChordTracker(
            on_reanalyze=lambda: easy_calls.__setitem__("reanalyze", easy_calls["reanalyze"] + 1),
            on_toggle_visibility=lambda: easy_calls.__setitem__("hide", easy_calls["hide"] + 1),
            on_toggle_lock=lambda: easy_calls.__setitem__("lock", easy_calls["lock"] + 1),
            on_toggle_click_through=lambda: easy_calls.__setitem__("ghost", easy_calls["ghost"] + 1),
            preset_id="alt_digits",
        )
        try:
            for fk in (K.f1, K.f9, K.f10, K.f12):
                self.assertIsNone(easy_tracker.normalize_key(fk))
            easy_tracker.handle_press(K.alt_l)
            easy_tracker.handle_press(KC.from_vk(0x31))
            easy_tracker.handle_press(KC.from_vk(0x31))  # auto-repeat ignored
            easy_tracker.handle_release(KC.from_vk(0x31))
            easy_tracker.handle_press(KC.from_vk(0x32))
            easy_tracker.handle_release(KC.from_vk(0x32))
            easy_tracker.handle_press(KC.from_vk(0x33))
            easy_tracker.handle_release(KC.from_vk(0x33))
            easy_tracker.handle_press(KC.from_vk(0x34))
            easy_tracker.handle_release(KC.from_vk(0x34))
            easy_tracker.handle_release(K.alt_l)
            self.assertEqual(easy_calls, {"reanalyze": 1, "hide": 1, "lock": 1, "ghost": 1})

            # Preset switch to Alt+A/H/L/G works with vk codes cleanly
            easy_tracker.set_preset("alt_letters")
            easy_tracker.handle_press(K.alt)
            easy_tracker.handle_press(KC.from_vk(ord("A")))
            easy_tracker.handle_release(KC.from_vk(ord("A")))
            easy_tracker.handle_press(KC.from_vk(ord("L")))
            easy_tracker.handle_release(KC.from_vk(ord("L")))
            easy_tracker.handle_release(K.alt)
            self.assertEqual(easy_calls["reanalyze"], 2)
            self.assertEqual(easy_calls["lock"], 2)
        finally:
            easy_tracker.stop()

        # 2. Optional Arrows(2s)+Shift+Space preset timing still behaves accurately
        calls = {"reanalyze": 0, "hide": 0, "lock": 0}
        tracker = sco.ShortcutChordTracker(
            on_reanalyze=lambda: calls.__setitem__("reanalyze", calls["reanalyze"] + 1),
            on_toggle_visibility=lambda: calls.__setitem__("hide", calls["hide"] + 1),
            on_toggle_lock=lambda: calls.__setitem__("lock", calls["lock"] + 1),
            preset_id="arrows_2s",
            hold_seconds=0.12,
        )
        try:
            self.assertEqual(sco.HOLD_SHORTCUT_SECONDS, 2.0)
            tracker.handle_press(K.up)
            tracker.handle_press(K.down)
            _t.sleep(0.03)
            tracker.handle_release(K.up)
            _t.sleep(0.14)
            tracker.handle_release(K.down)
            self.assertEqual(calls["reanalyze"], 0)

            tracker.handle_press(K.up)
            tracker.handle_press(K.down)
            _t.sleep(0.20)
            self.assertEqual(calls["reanalyze"], 1)
            tracker.handle_release(K.up)
            tracker.handle_release(K.down)

            tracker.handle_press(K.left)
            tracker.handle_press(K.right)
            _t.sleep(0.18)
            self.assertEqual(calls["hide"], 1)
            tracker.handle_release(K.left)
            tracker.handle_release(K.right)

            tracker.handle_press(K.shift)
            tracker.handle_press(K.space)
            tracker.handle_press(K.space)
            self.assertEqual(calls["lock"], 1)
            tracker.handle_release(K.space)
            tracker.handle_release(K.shift)
        finally:
            tracker.stop()

    def test_api_quota_tracker_rate_limit_remaining_codes_and_fast_solve(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            q_path = os.path.join(td, "quota.json")
            qt = sco.ApiQuotaTracker(store_path=q_path)
            key = "AQ.test_rate_limit_key_abc"

            # 1. User / tier RPD limit -> exact codes remaining calculation (2 req/code default)
            qt.set_tier_or_custom_limits(key, "gemini", preset_id="gemini_free_20", rpm_limit=10, rpd_limit=20)
            for _ in range(4):
                qt.record_success(key, "gemini", {"model": "gemini-3.5-flash", "usage": {"serviceTier": "standard"}})
            snap = qt.get_snapshot(key, "gemini")
            self.assertEqual(snap["used_today"], 4)
            self.assertEqual(snap["rpd_remaining"], 16)
            self.assertEqual(snap["codes_today"], 8)
            self.assertIn("8 codes today", snap["badge_text"])

            # 2. Gemini 429 QuotaFailure JSON automatically learns limit, remaining=0, retry delay
            err_429 = (
                'Gemini HTTP 429: {"error":{"code":429,"status":"RESOURCE_EXHAUSTED",'
                '"details":[{"@type":"type.googleapis.com/google.rpc.QuotaFailure",'
                '"violations":[{"quotaMetric":"generativelanguage.googleapis.com/generate_requests_per_day","quotaValue":"20"}]},'
                '{"@type":"type.googleapis.com/google.rpc.RetryInfo","retryDelay":"38s"}]}}'
            )
            parsed = qt.record_error(key, "gemini", err_429, {})
            self.assertTrue(parsed["is_rate_limit"])
            self.assertEqual(parsed["rpd_limit"], 20)
            snap_after = qt.get_snapshot(key, "gemini")
            self.assertTrue(snap_after["is_rate_limited"])
            self.assertEqual(snap_after["codes_today"], 0)
            self.assertIn("0 codes left today", snap_after["badge_text"])

            # 3. Single-image speed path: process_screenshot skips re-uploading image to generate_solution when complete
            backend = FakeBackend()
            analyzer = sco.SmartCodingAnalyzer(lambda: backend, quota_tracker=qt)
            engine = sco.CodingSessionEngine(analyzer)
            fresh_key = "AQ.fresh_fast_key_xyz"
            backend.raw_keys = [fresh_key]
            qt.set_tier_or_custom_limits(fresh_key, "gemini", preset_id="gemini_free_250")

            backend.queue_json({
                "has_programming_question": True,
                "is_complete_question": True,
                "question_title": "Add Nums",
                "problem_statement": "Print the sum of two integers a and b.",
                "input_format": "Two integers a and b",
                "output_format": "One integer sum",
                "constraints": "1 <= a, b <= 10^9",
                "sample_test_cases": [{"input": "2 5", "output": "7", "explanation": ""}],
                "detected_language": "Python",
                "existing_code": "",
                "io_style": "stdin_stdout",
            })
            backend.queue_json({
                "code": "a, b = map(int, input().split())\nprint(a + b)\n",
                "time_complexity": "O(1)",
                "space_complexity": "O(1)",
                "edge_cases": [],
                "explanation": "Add inputs.",
                "sample_validation": [],
            })
            out = engine.process_screenshot(_make_sample_image("Speed Check"), selected_language="Python")
            self.assertEqual(out.scenario, "C_NEW_QUESTION")
            self.assertTrue(out.timing_summary.endswith(")"))
            self.assertTrue(backend.calls[0]["has_image"])
            self.assertFalse(backend.calls[1]["has_image"])  # Step 2 skipped duplicate image upload!

    def test_nvidia_nim_and_groq_providers_and_key_rotation(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            qt = sco.ApiQuotaTracker(store_path=os.path.join(td, "q2.json"))

            # 1. NVIDIA NIM detection & baseline ~40 RPM quota estimate
            b_nim = vision_agent.AntigravityBackend("nvapi-fake-nim-key-12345")
            self.assertEqual(b_nim.provider, "nvidia")
            self.assertEqual(b_nim.client, "NVIDIA_ONLINE")
            snap_nim = qt.get_snapshot("nvapi-fake-nim-key-12345", "nvidia")
            self.assertEqual(snap_nim["rpm_limit"], 40)
            self.assertEqual(snap_nim["codes_this_min"], 20)

            # 2. GroqCloud detection & 30 RPM / 1000 RPD quota + hybrid rotation away from Groq for vision
            b_hyb = vision_agent.AntigravityBackend("gsk_fake_groq_key_1, nvapi-fake-nim-key-2")
            self.assertEqual(b_hyb.provider, "groq")
            snap_groq = qt.get_snapshot("gsk_fake_groq_key_1", "groq")
            self.assertEqual(snap_groq["rpd_limit"], 1000)
            self.assertEqual(snap_groq["codes_today"], 500)

            analyzer = sco.SmartCodingAnalyzer(lambda: b_hyb, quota_tracker=qt)
            fake_extract = '{"has_programming_question": false, "question_title": "", "problem_statement": ""}'
            with patch.object(b_hyb, "_openai_compat_call", return_value=fake_extract) as mock_compat:
                ctx = analyzer.extract_question_and_code(_make_sample_image("NIM Vision Fallback"))
                self.assertFalse(ctx.has_programming_question)
                self.assertEqual(mock_compat.call_args.args[0], "nvidia")

    def test_overlay_type_into_editor_and_alt5_shortcut(self):
        typed_calls = {"hide": 0, "type_hotkey": 0}
        overlay = sco.SmartCodingOverlay(self.root)
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        overlay.update()

        try:
            self.assertEqual(overlay.btn_type_code.cget("state"), "normal")

            # Verify Alt+5 invokes type_code action
            KC = sco.pynput_keyboard.KeyCode
            K = sco.pynput_keyboard.Key
            tracker = sco.ShortcutChordTracker(
                on_reanalyze=lambda: None,
                on_toggle_visibility=lambda: None,
                on_toggle_lock=lambda: None,
                on_type_code=lambda: typed_calls.__setitem__("type_hotkey", typed_calls["type_hotkey"] + 1),
                preset_id="alt_digits",
            )
            tracker.handle_press(K.alt_l)
            tracker.handle_press(KC.from_vk(0x35))
            tracker.handle_release(KC.from_vk(0x35))
            tracker.handle_release(K.alt_l)
            tracker.stop()
            self.assertEqual(typed_calls["type_hotkey"], 1)

            # Verify keystroke helper types clean lines directly without clipboard paste
            emitted = []

            class FakeKbCtrl:
                def type(self, ch):
                    emitted.append(ch)

                def press(self, key):
                    if key == K.enter:
                        emitted.append("\n")

                def release(self, key):
                    pass

            overlay._abort_typing_event.clear()
            with patch("smart_coding_overlay.time.sleep", return_value=None):
                overlay._type_payload_keystrokes(FakeKbCtrl(), "a = 1\nprint(a)")
            self.assertEqual("".join(emitted), "a = 1\nprint(a)")

            # Compliance block prevents typing into restricted environments
            overlay.engine.session_cache.prev_solution = sco.GeneratedSolution(language="Python", code="print(1)")
            overlay._set_box_text("Code", "print(1)")
            with patch.object(
                overlay.compliance_guard,
                "is_authorized_practice_environment",
                return_value=sco.ComplianceStatus(allowed=False, reason="Locked Exam", detected_app="exam.exe"),
            ):
                overlay.trigger_type_into_editor()
                self.assertEqual(overlay.analysis_state, "Error")
                self.assertFalse(overlay._is_typing_to_editor)
        finally:
            overlay.close_overlay()

    def test_dead_provider_automatic_failover_nvidia_and_groq(self):
        import json as _json
        import tempfile

        # 1. Multi-key validator keeps live key active when one provider key is dead
        with patch.object(
            vision_agent,
            "_validate_single_ai_key",
            side_effect=[
                (False, "Invalid NVIDIA NIM Key (HTTP 401)"),
                (True, "GroqCloud Key valid!"),
            ],
        ):
            ok_multi, msg_multi = vision_agent.validate_ai_uplink_key("nvapi-dead-1, gsk_live_2")
        self.assertTrue(ok_multi)
        self.assertIn("NVIDIA NIM: DEAD", msg_multi)
        self.assertIn("GroqCloud: OK", msg_multi)

        with tempfile.TemporaryDirectory() as td:
            qt = sco.ApiQuotaTracker(store_path=os.path.join(td, "failover_q.json"))

            # 2. If NVIDIA dies (401/503) during coding, analyzer switches cleanly to Groq and remembers health
            backend = vision_agent.AntigravityBackend("nvapi-dead-key, gsk_live-key")
            analyzer = sco.SmartCodingAnalyzer(lambda: backend, quota_tracker=qt)
            seen_providers = []

            def compat_nv_dead_then_groq(prov, prompt="", sys_inst="", image=None, images=None, temperature=0.1, preferred_model=None, max_tokens=None):
                seen_providers.append(prov)
                if prov == "nvidia":
                    raise RuntimeError("Nvidia HTTP 401: Invalid API key")
                return _json.dumps({
                    "code": "a, b = map(int, input().split())\nprint(a + b)\n",
                    "io_handling": "stdin/stdout",
                    "time_complexity": "O(1)",
                    "space_complexity": "O(1)",
                    "edge_cases": [],
                    "explanation": "Add inputs.",
                    "sample_validation": [],
                })

            ctx_q = sco.ExtractedQuestionContext(
                has_programming_question=True,
                question_title="Sum Two",
                problem_statement="Print a + b.",
                input_format="Two ints",
                output_format="One int",
                sample_test_cases=[{"input": "3 4", "output": "7", "explanation": ""}],
                detected_language="Python",
                io_style="stdin_stdout",
                is_complete_question=True,
            )

            with patch.object(backend, "_openai_compat_call", side_effect=compat_nv_dead_then_groq):
                # Even if an image was still passed to generate_solution, it falls back cleanly to Groq text!
                sol = analyzer.generate_solution(ctx_q, "Python", image=_make_sample_image("Sum Two"))
            self.assertIn("print(a + b)", sol.code)
            self.assertEqual(seen_providers, ["nvidia", "groq"])
            self.assertIn("GROQ", analyzer.last_failover_notice)
            snap_dead = qt.get_snapshot("nvapi-dead-key", "nvidia")
            self.assertTrue(snap_dead["is_dead"])

            # Next text call goes straight to healthy Groq first (does not retry known dead NVIDIA key)
            seen_providers.clear()
            with patch.object(backend, "_openai_compat_call", side_effect=compat_nv_dead_then_groq):
                sol2 = analyzer.generate_solution(ctx_q, "Python", image=None)
            self.assertIn("print(a + b)", sol2.code)
            self.assertEqual(seen_providers, ["groq"])

            # 3. Reverse direction: if Groq dies (503/429), switches cleanly to live NVIDIA NIM without double-rotation
            qt2 = sco.ApiQuotaTracker(store_path=os.path.join(td, "failover_q2.json"))
            backend_rev = vision_agent.AntigravityBackend("gsk_dead-key, nvapi-live-key")
            analyzer_rev = sco.SmartCodingAnalyzer(lambda: backend_rev, quota_tracker=qt2)
            rev_providers = []

            def compat_groq_dead_then_nv(prov, prompt="", sys_inst="", image=None, images=None, temperature=0.1, preferred_model=None, max_tokens=None):
                rev_providers.append(prov)
                if prov == "groq":
                    raise RuntimeError("Groq HTTP 503: Service Unavailable")
                return _json.dumps({
                    "code": "print(int(input()) * 2)\n",
                    "io_handling": "stdin",
                    "time_complexity": "O(1)",
                    "space_complexity": "O(1)",
                    "edge_cases": [],
                    "explanation": "Double.",
                    "sample_validation": [],
                })

            ctx_double = sco.ExtractedQuestionContext(
                has_programming_question=True,
                question_title="Double Int",
                problem_statement="Print 2 * n.",
                input_format="One int",
                output_format="One int",
                sample_test_cases=[{"input": "5", "output": "10", "explanation": ""}],
                detected_language="Python",
                io_style="stdin_stdout",
                is_complete_question=True,
            )
            with patch.object(backend_rev, "_openai_compat_call", side_effect=compat_groq_dead_then_nv):
                sol_rev = analyzer_rev.generate_solution(ctx_double, "Python", image=None)
            self.assertIn("int(input()) * 2", sol_rev.code)
            self.assertEqual(rev_providers, ["groq", "nvidia"])
            self.assertEqual(backend_rev.provider, "nvidia")

            # 4. AntigravityBackend direct methods (from_text / from_image) also fail over cleanly
            b_direct = vision_agent.AntigravityBackend("nvapi-k1, gsk_k2, AIzaFakeGemini3")
            text_calls = []

            def direct_compat(prov, **kwargs):
                text_calls.append(prov)
                if prov == "nvidia":
                    raise RuntimeError("Nvidia HTTP 403: Revoked")
                return "def solve():\n    return 42"

            with patch.object(b_direct, "_openai_compat_call", side_effect=direct_compat):
                code_out = b_direct.from_text("Return 42", "Python")
            self.assertIn("return 42", code_out)
            self.assertEqual(text_calls, ["nvidia", "groq"])

            # Image call when NVIDIA dies routes to 3rd vision provider (Gemini) cleanly skipping Groq
            b_direct2 = vision_agent.AntigravityBackend("nvapi-k1, gsk_k2, AIzaFakeGemini3")
            vis_calls = []

            def direct_vis(prov, **kwargs):
                vis_calls.append(prov)
                raise RuntimeError("Nvidia HTTP 503: Down")

            fake_gemini_resp = type("_R", (), {"text": "print('from gemini backup')"})()
            with patch.object(b_direct2, "_openai_compat_call", side_effect=direct_vis), \
                 patch.object(b_direct2, "_generate_with_fallback", return_value=fake_gemini_resp):
                img_out = b_direct2.from_image(_make_sample_image("Backup Vision"), "Python")
            self.assertIn("from gemini backup", img_out)
            self.assertEqual(vis_calls, ["nvidia"])
            self.assertEqual(b_direct2.provider, "gemini")

    def test_provider_portal_links_and_model_selector(self):
        # 1. Verify OverlayApiKeyModal exposes all 4 provider links and universal model selector
        overlay = sco.SmartCodingOverlay(
            self.root,
            provider_links=vision_agent.AI_PROVIDER_LINKS,
            model_choices=vision_agent.AI_MODEL_CHOICES,
        )
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        self.fake_app.session["api_key"] = "nvapi-old-1, gsk_old-2"
        self.fake_app.session["openrouter_model"] = "Auto-Best (Recommended)"
        overlay.update()

        try:
            saved_payload = {}

            def _cap_key(k):
                saved_payload["key"] = k
                self.fake_app.session["api_key"] = k

            def _cap_model(m):
                saved_payload["model"] = m
                self.fake_app.session["openrouter_model"] = m
                self.fake_app.backend.preferred_model = m

            modal = sco.OverlayApiKeyModal(
                overlay,
                current_key=self.fake_app.session["api_key"],
                validator_fn=None,
                on_save=_cap_key,
                provider_links=vision_agent.AI_PROVIDER_LINKS,
                model_choices=vision_agent.AI_MODEL_CHOICES,
                current_model=self.fake_app.session["openrouter_model"],
                on_save_model=_cap_model,
            )
            modal.update()

            self.assertEqual(
                set(modal.provider_link_buttons.keys()),
                {"nvidia", "groq", "gemini", "openrouter"},
            )
            opened_urls = []
            with patch.object(sco.webbrowser, "open", side_effect=opened_urls.append):
                for pid in ("nvidia", "groq", "gemini", "openrouter"):
                    modal.provider_link_buttons[pid].invoke()
            self.assertEqual(
                opened_urls,
                [
                    "https://build.nvidia.com/explore/discover",
                    "https://console.groq.com/keys",
                    "https://aistudio.google.com/app/apikey",
                    "https://openrouter.ai/keys",
                ],
            )

            # Pick a specific NVIDIA model & save directly
            modal.model_var.set("poolside/laguna-xs-2.1")
            modal._save_without_test()
            self.assertEqual(saved_payload.get("model"), "poolside/laguna-xs-2.1")
            self.assertEqual(self.fake_app.backend.preferred_model, "poolside/laguna-xs-2.1")

            # 2. Verify AntigravityBackend matches selected model only to its owning provider
            b = vision_agent.AntigravityBackend("nvapi-k1, gsk_k2", preferred_model="poolside/laguna-xs-2.1")
            self.assertTrue(b._model_matches_provider("poolside/laguna-xs-2.1", "nvidia", has_vision=False))
            self.assertFalse(b._model_matches_provider("poolside/laguna-xs-2.1", "nvidia", has_vision=True))
            self.assertFalse(b._model_matches_provider("poolside/laguna-xs-2.1", "groq", has_vision=False))
            self.assertTrue(b._model_matches_provider("openai/gpt-oss-120b", "groq", has_vision=False))
            self.assertTrue(b._model_matches_provider("gemini-3-flash-preview", "gemini", has_vision=True))

            # Selected NVIDIA model is placed first in request payload on NVIDIA text call
            import io
            import json as _json
            seen_models = []

            def _fake_urlopen(req, timeout=16):
                body = _json.loads(req.data.decode("utf-8"))
                seen_models.append(body.get("model"))
                resp_obj = {"choices": [{"message": {"content": "print(123)"}}]}
                raw = _json.dumps(resp_obj).encode("utf-8")

                class _Resp(io.BytesIO):
                    headers = {}
                    def __enter__(self): return self
                    def __exit__(self, *args): pass

                return _Resp(raw)

            with patch.object(b, "_check_campus_lock_cached", return_value=None), \
                 patch("urllib.request.urlopen", side_effect=_fake_urlopen):
                out_nv = b._openai_compat_call("nvidia", "print 123")
            self.assertEqual(out_nv, "print(123)")
            self.assertEqual(seen_models[0], "poolside/laguna-xs-2.1")
        finally:
            overlay.close_overlay()

    def test_local_ocr_and_gemini_per_model_429_fallback(self):
        import json as _json
        import tempfile

        # 1. Per-model Gemini 429 Daily Quota on gemini-3-flash-preview falls back to working gemini-2.5-flash
        b_gem = vision_agent.AntigravityBackend("AQ.FakePerModelQuotaKey")
        b_gem.client = "GEMINI_REST_ONLINE"
        tried_gem = []

        def _fake_gem_rest(contents, cfg, model_name, api_key):
            tried_gem.append(model_name)
            if len(tried_gem) == 1:
                raise RuntimeError('Gemini HTTP 429: {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}')
            return type("_R", (), {"text": "OK"})()

        with patch.object(b_gem, "_check_campus_lock_cached", return_value=None), \
             patch.object(b_gem, "_gemini_rest_generate", side_effect=_fake_gem_rest):
            resp = b_gem._generate_with_fallback("Reply OK", {})
        self.assertEqual(resp.text, "OK")
        self.assertEqual(len(tried_gem), 2)

        # 2. If NVIDIA Vision fails (503) and only Groq (text-only) remains healthy, extract_question_and_code uses OCR + Groq
        with tempfile.TemporaryDirectory() as td:
            qt = sco.ApiQuotaTracker(store_path=os.path.join(td, "ocr_q.json"))
            b_hyb = vision_agent.AntigravityBackend("nvapi-vision-down, gsk_fast-text")
            analyzer = sco.SmartCodingAnalyzer(lambda: b_hyb, quota_tracker=qt)
            calls = []

            def _fake_compat(prov, prompt="", sys_inst="", image=None, images=None, temperature=0.1, preferred_model=None, max_tokens=None):
                calls.append((prov, image is not None, "SCREEN OCR START" in prompt))
                if prov == "nvidia":
                    raise RuntimeError("Nvidia HTTP 503: content safety screening unavailable")
                return _json.dumps({
                    "has_programming_question": True,
                    "is_complete_question": True,
                    "question_title": "Sum Two",
                    "problem_statement": "Read a b and print a+b.",
                    "sample_test_cases": [{"input": "2 5", "output": "7", "explanation": ""}],
                    "detected_language": "Python",
                    "io_style": "stdin_stdout",
                })

            with patch("smart_coding_overlay.time.sleep", return_value=None), \
                 patch.object(b_hyb, "_openai_compat_call", side_effect=_fake_compat), \
                 patch.object(sco, "extract_screen_text_locally", return_value="Problem: Sum Two\nInput: 2 5 Output: 7"):
                ctx = analyzer.extract_question_and_code(_make_sample_image("OCR Failover"), "Python")
            self.assertTrue(ctx.has_programming_question)
            self.assertEqual(ctx.question_title, "Sum Two")
            self.assertIn(("nvidia", True, False), calls)
            self.assertEqual(calls[-1], ("groq", False, True))
            self.assertIn("OCR+GROQ", analyzer.last_failover_notice)

    def test_alt8_mcq_shortcut_and_editor_display(self):
        import json as _json
        import tempfile

        K = sco.pynput_keyboard.Key
        KC = sco.pynput_keyboard.KeyCode

        # 1. ShortcutChordTracker invokes on_solve_mcq cleanly on Alt+8 across presets
        mcq_hits = {"n": 0}
        for preset in ("alt_digits", "alt_letters", "arrows_2s"):
            tracker = sco.ShortcutChordTracker(
                on_reanalyze=lambda: None,
                on_toggle_visibility=lambda: None,
                on_toggle_lock=lambda: None,
                on_solve_mcq=lambda: mcq_hits.__setitem__("n", mcq_hits["n"] + 1),
                preset_id=preset,
            )
            tracker.handle_press(K.alt_l)
            tracker.handle_press(KC.from_vk(0x38))
            tracker.handle_press(KC.from_vk(0x38))  # auto-repeat ignored
            tracker.handle_release(KC.from_vk(0x38))
            tracker.handle_release(K.alt_l)
            tracker.stop()
        self.assertEqual(mcq_hits["n"], 3)

        # 2. Analyzer MCQ formatting outputs Correct Option + Option Name without duplicating letter prefix
        with tempfile.TemporaryDirectory() as td:
            qt = sco.ApiQuotaTracker(store_path=os.path.join(td, "mcq_q.json"))
            b_hyb = vision_agent.AntigravityBackend("nvapi-vision-down, gsk_fast-text")
            analyzer = sco.SmartCodingAnalyzer(lambda: b_hyb, quota_tracker=qt)

            def _mcq_compat(prov, prompt="", sys_inst="", image=None, images=None, temperature=0.1, preferred_model=None, max_tokens=None):
                if prov == "nvidia":
                    raise RuntimeError("Nvidia HTTP 503: vision safety unavailable")
                return _json.dumps({
                    "has_mcq_question": True,
                    "questions": [{
                        "question_number": "4",
                        "question_text": "What is the worst-case time complexity of Merge Sort?",
                        "correct_option_letter": "B",
                        "correct_option_name": "B) O(N log N)",
                        "all_options": ["A) O(N)", "B) O(N log N)", "C) O(N^2)", "D) O(1)"],
                        "explanation": "Divide and conquer halves in log N levels with O(N) merge.",
                    }],
                })

            with patch("smart_coding_overlay.time.sleep", return_value=None), \
                 patch.object(b_hyb, "_openai_compat_call", side_effect=_mcq_compat), \
                 patch.object(sco, "extract_screen_text_locally", return_value="Q4. Merge Sort complexity A) O(N) B) O(N log N)"):
                res = analyzer.analyze_mcq_screenshot(_make_sample_image("MCQ Merge Sort"))

            self.assertTrue(res.has_mcq_question)
            self.assertEqual(res.headline_answer, "B) O(N log N)")
            self.assertIn("CORRECT OPTION: B) O(N log N)", res.editor_text)
            self.assertIn("▶ B) O(N log N)   <-- CORRECT", res.editor_text)

        # 3. Overlay UI: trigger_mcq_analysis opens hidden overlay, selects MCQs tab, enforces compliance, and populates editor & copy/type payload
        overlay = sco.SmartCodingOverlay(self.root)
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        overlay.has_capture_consent = True
        overlay.hide_overlay()
        overlay.update()

        try:
            # Restricted exam blocks Alt+8 MCQ solve
            with patch.object(
                overlay.compliance_guard,
                "is_authorized_practice_environment",
                return_value=sco.ComplianceStatus(allowed=False, reason="Locked Browser", detected_app="seb.exe"),
            ):
                overlay.trigger_mcq_analysis()
                self.assertEqual(overlay.analysis_state, "Error")

            # Clear compliance & apply MCQ outcome cleanly
            overlay.recheck_compliance()
            sample_res = sco.McqAnalysisResult(
                has_mcq_question=True,
                items=[sco.McqAnswerItem(
                    question_number="1",
                    question_text="Which data structure supports LIFO?",
                    correct_option_letter="C",
                    correct_option_name="Stack",
                    all_options=["A) Queue", "B) Heap", "C) Stack", "D) Graph"],
                    explanation="Last-In First-Out.",
                )],
                headline_answer="C) Stack",
                editor_text="✅ CORRECT OPTION: C) Stack\n...",
                timing_summary="0.4s",
            )
            with patch.object(overlay, "_run_mcq_capture_cycle"):
                overlay.trigger_mcq_analysis()
            self.assertTrue(overlay.is_overlay_visible)
            self.assertEqual(overlay.active_tab_var.get(), "MCQs")

            overlay._apply_mcq_result(sample_res)
            self.assertIn("C) Stack", overlay.lbl_error_strip.cget("text"))
            self.assertIn("C) Stack", overlay._get_box_text("MCQs"))
            self.assertEqual(overlay._current_active_code_payload(), "C) Stack")
            overlay.copy_current_code()
            self.assertEqual(overlay.clipboard_get().strip(), "C) Stack")

            # 4. Alt+7 chord switches back cleanly from MCQs to Code editor & restores active Code banners
            code_hits = {"n": 0}
            t7 = sco.ShortcutChordTracker(
                on_reanalyze=lambda: None,
                on_toggle_visibility=lambda: None,
                on_toggle_lock=lambda: None,
                on_switch_code=lambda: code_hits.__setitem__("n", code_hits["n"] + 1),
                preset_id="alt_digits",
            )
            t7.handle_press(K.alt_l)
            t7.handle_press(KC.from_vk(0x37))
            t7.handle_release(KC.from_vk(0x37))
            t7.handle_release(K.alt_l)
            t7.stop()
            self.assertEqual(code_hits["n"], 1)

            overlay.engine.session_cache.prev_question = sco.ExtractedQuestionContext(
                has_programming_question=True, question_title="Two Sum"
            )
            overlay.engine.session_cache.prev_solution = sco.GeneratedSolution(
                language="Python", code="print(99)", syntax_message="Syntax OK"
            )
            overlay.hide_overlay()
            overlay.switch_to_code_editor()
            self.assertTrue(overlay.is_overlay_visible)
            self.assertEqual(overlay.active_tab_var.get(), "Code")
            self.assertEqual(overlay._get_box_text("Code"), "print(99)")
            self.assertEqual(overlay.lbl_question_title.cget("text"), "Two Sum")
            self.assertIn("Verified Solution Ready", overlay.lbl_error_strip.cget("text"))
            self.assertEqual(overlay.btn_copy_code.cget("text"), "📋 COPY CODE")
        finally:
            overlay.close_overlay()

    def test_api_settings_persist_across_logout_and_relogin(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            sess_path = os.path.join(td, ".alpha_session.json")
            api_path = os.path.join(td, ".api_settings.json")
            with patch.object(vision_agent, "DATA_DIR", td), \
                 patch.object(vision_agent, "SESSION_FILE", sess_path), \
                 patch.object(vision_agent, "API_CONFIG_FILE", api_path):
                # 1. User logs in & links API keys + model
                vision_agent.save_session({
                    "role": "student",
                    "name": "Student One",
                    "roll": "R123",
                    "api_key": "nvapi-perm-1, gsk_perm_2",
                    "openrouter_model": "openai/gpt-oss-120b",
                })
                loaded = vision_agent.load_session()
                self.assertEqual(loaded["api_key"], "nvapi-perm-1, gsk_perm_2")
                self.assertEqual(loaded["openrouter_model"], "openai/gpt-oss-120b")

                # 2. User logs out (save_session({})) -> role/identity cleared, API & model STAY permanent!
                vision_agent.save_session({})
                after_logout = vision_agent.load_session()
                self.assertIsNone(after_logout.get("role"))
                self.assertIsNone(after_logout.get("roll"))
                self.assertEqual(after_logout.get("api_key"), "nvapi-perm-1, gsk_perm_2")
                self.assertEqual(after_logout.get("openrouter_model"), "openai/gpt-oss-120b")

                # 3. Simulate logging in as another student/admin (without entering api_key) -> preserved cleanly
                class _DummyWiz:
                    _stop_anim = threading.Event()
                    user_data = {"role": "student", "name": "Next User", "roll": "R999"}
                    session = {}
                    success = False
                    def destroy(self): pass

                vision_agent.OnboardingWizard._finish(_DummyWiz())
                relogged = vision_agent.load_session()
                self.assertEqual(relogged.get("role"), "student")
                self.assertEqual(relogged.get("api_key"), "nvapi-perm-1, gsk_perm_2")
                self.assertEqual(relogged.get("openrouter_model"), "openai/gpt-oss-120b")

                # 4. Explicit clear key removes it cleanly until set again
                vision_agent.save_saved_api_config(api_key="", force_clear_key=True)
                vision_agent.save_session({})
                cleared = vision_agent.load_session()
                self.assertEqual(cleared.get("api_key", ""), "")

    def test_selective_roll_unblock_smart_interviews_and_group_broadcast(self):
        self.assertEqual(vision_agent.APP_VERSION, "v4.5")
        for target_roll in ("26B11DS529", "26B11DS204", "26B11DS507"):
            self.assertIn(target_roll, vision_agent.ONLY_US_WHITELIST)

        strict_lock = {"enabled": True, "notice": "Maintenance"}
        self.assertFalse(vision_agent.has_system_lock_exceptions(strict_lock))
        self.assertFalse(vision_agent.is_system_lock_exempt("26B11DS529", "student", strict_lock, user_groups={}))
        self.assertTrue(vision_agent.is_system_lock_exempt("ADMIN_001", "admin", strict_lock, user_groups={}))

        selective_lock = {
            "enabled": True,
            "notice": "Campus maintenance active",
            "unblocked_rolls": ["26B11DS529", "26B11DS204", "26B11DS507"],
            "unblocked_groups": ["only us"],
        }
        fake_groups = {
            "only us": {
                "members": list(vision_agent.ONLY_US_WHITELIST),
                "branch_filter": "DS",
                "smart_interviews_access": True,
                "unblock_lock": True,
            }
        }
        self.assertTrue(vision_agent.has_system_lock_exceptions(selective_lock))
        for allowed_roll in ("26B11DS529", "26B11DS204", "26B11DS507", "26B11DS514"):
            self.assertTrue(
                vision_agent.is_system_lock_exempt(allowed_roll, "student", selective_lock, user_groups=fake_groups)
            )
        self.assertFalse(
            vision_agent.is_system_lock_exempt("26B11DS438", "student", selective_lock, user_groups=fake_groups)
        )

        # AntigravityBackend lock check lets unblocked student run, blocks general student
        backend = vision_agent.AntigravityBackend(api_key="")
        with patch.object(vision_agent, "get_system_lock_info", return_value=selective_lock), \
             patch.object(vision_agent, "get_user_groups", return_value=fake_groups), \
             patch.object(vision_agent, "_firebase_request", return_value={"maintenance_disabled": False}):
            with patch.object(vision_agent, "load_session", return_value={"role": "student", "roll": "26B11DS529"}):
                backend._lock_cache = None
                backend._check_campus_lock_cached()  # should not raise

            with patch.object(vision_agent, "load_session", return_value={"role": "student", "roll": "26B11DS438"}):
                backend._lock_cache = None
                with self.assertRaises(RuntimeError):
                    backend._check_campus_lock_cached()

        # Smart Interviews & Broadcast eligibility (must not leak to non-member DS branch roll)
        dummy_app_unblocked = type("_App", (), {
            "session": {"role": "student", "roll": "26B11DS507", "branch": "DS"},
            "user_groups_cache": fake_groups,
        })()
        dummy_app_blocked = type("_App", (), {
            "session": {"role": "student", "roll": "26B11DS438", "branch": "DS"},
            "user_groups_cache": fake_groups,
        })()
        with patch.object(vision_agent, "get_user_groups", return_value=fake_groups), \
             patch.object(vision_agent, "_firebase_request", side_effect=lambda p, **kw: fake_groups["only us"] if "only" in p else {"authorized_users": []}):
            self.assertTrue(vision_agent.AutoCoderApp._check_smart_interviews_access(dummy_app_unblocked))
            self.assertTrue(vision_agent.AutoCoderApp._is_user_eligible_for_broadcast(dummy_app_unblocked, "GROUP: only us"))
            self.assertFalse(vision_agent.AutoCoderApp._check_smart_interviews_access(dummy_app_blocked))
            self.assertFalse(vision_agent.AutoCoderApp._is_user_eligible_for_broadcast(dummy_app_blocked, "GROUP: only us"))

        # OnboardingWizard selective login gate
        called = []
        wiz = vision_agent.OnboardingWizard.__new__(vision_agent.OnboardingWizard)
        with patch.object(vision_agent, "get_system_lock_info", return_value=selective_lock), \
             patch.object(vision_agent, "get_user_groups", return_value=fake_groups), \
             patch.object(vision_agent, "_firebase_request", return_value={}), \
             patch.object(vision_agent.messagebox, "showwarning") as warn_mock:
            wiz._safe_student_step(lambda: called.append("opened"))
            self.assertEqual(called, ["opened"])
            self.assertFalse(wiz._abort_if_roll_locked("26b11ds204"))
            self.assertFalse(warn_mock.called)
            self.assertTrue(wiz._abort_if_roll_locked("26B11DS438"))
            self.assertTrue(warn_mock.called)

    def test_student_login_asks_roll_first_then_unlocks_password(self):
        selective_lock = {
            "enabled": True,
            "notice": "Campus maintenance active",
            "unblocked_rolls": ["26B11DS529", "26B11DS204", "26B11DS507"],
            "unblocked_groups": ["only us"],
        }
        fake_groups = {
            "only us": {
                "members": list(vision_agent.ONLY_US_WHITELIST),
                "branch_filter": "ALL BRANCHES",
                "smart_interviews_access": True,
                "unblock_lock": True,
            }
        }
        fake_students = {
            "26B11DS529": {"name": "PRAGADA GNANA DEEP", "branch": "DS", "password": "secret"},
            "26B11DS438": {"name": "LOCKED STUDENT", "branch": "DS", "password": "secret"},
        }

        def _fake_find(ident, db=None):
            k = str(ident).strip().upper()
            if k in fake_students:
                return k, dict(fake_students[k])
            return None, None

        with patch.object(vision_agent, "get_system_lock_info", return_value=selective_lock), \
             patch.object(vision_agent, "get_user_groups", return_value=fake_groups), \
             patch.object(vision_agent, "find_student", side_effect=_fake_find), \
             patch.object(vision_agent, "load_cloud_db", return_value=fake_students), \
             patch.object(vision_agent, "_firebase_request", return_value={}), \
             patch.object(vision_agent.OnboardingWizard, "_check_onboarding_auto_update", return_value=None), \
             patch.object(vision_agent.messagebox, "showwarning") as warn_mock:
            wiz = vision_agent.OnboardingWizard()
            try:
                wiz.withdraw()
                wiz.update()
                # Clicking [2] STUDENT LOGIN opens roll prompt directly without popup
                wiz._safe_student_step(wiz._render_step_student_login)
                wiz.update()
                self.assertFalse(warn_mock.called)
                self.assertEqual(wiz.pw_frame.winfo_manager(), "")
                self.assertEqual(wiz.btn_login.winfo_manager(), "")
                self.assertEqual(wiz.btn_confirm_roll.winfo_manager(), "pack")

                # Locked roll keeps password hidden
                wiz.log_roll.delete(0, "end")
                wiz.log_roll.insert(0, "26B11DS438")
                ok_locked = wiz._confirm_login_roll()
                wiz.update()
                self.assertFalse(ok_locked)
                self.assertEqual(wiz.pw_frame.winfo_manager(), "")
                self.assertEqual(wiz.btn_login.winfo_manager(), "")
                self.assertFalse(warn_mock.called)

                # Unblocked roll confirms and unlocks password entry
                wiz.log_roll.delete(0, "end")
                wiz.log_roll.insert(0, "26b11ds529")
                ok_open = wiz._confirm_login_roll()
                wiz.update()
                self.assertTrue(ok_open)
                self.assertEqual(wiz.pw_frame.winfo_manager(), "pack")
                self.assertEqual(wiz.btn_login.winfo_manager(), "pack")
                self.assertEqual(wiz.btn_confirm_roll.winfo_manager(), "")
                self.assertEqual(wiz.log_roll.get(), "26B11DS529")

                # Enter password & log in cleanly
                wiz.log_pw.insert(0, "secret")
                with patch.object(wiz, "_render_step_welcome") as welcome_mock:
                    wiz._verify_student_login()
                    self.assertTrue(welcome_mock.called)
                    self.assertEqual(wiz.user_data.get("roll"), "26B11DS529")
            finally:
                try:
                    if wiz.winfo_exists():
                        wiz.destroy()
                except Exception:
                    pass

    def test_alt7_and_alt8_direct_screen_capture_without_consent_prompt(self):
        overlay = sco.SmartCodingOverlay(self.root)
        overlay.app = self.fake_app
        self.fake_app.smart_coding_overlay = overlay
        try:
            overlay.hide_overlay()
            overlay.update()

            # Compliance lock still blocks both Alt+7 and Alt+8
            with patch.object(
                overlay.compliance_guard,
                "is_authorized_practice_environment",
                return_value=sco.ComplianceStatus(allowed=False, reason="Locked Browser", detected_app="seb.exe"),
            ):
                overlay.switch_to_code_editor()
                self.assertEqual(overlay.analysis_state, "Error")
                overlay.recheck_compliance()
                overlay.trigger_mcq_analysis()
                self.assertEqual(overlay.analysis_state, "Error")

            overlay.recheck_compliance()

            # Alt+8 shares screen & analyzes MCQ immediately without opening CaptureConsentModal
            overlay.has_capture_consent = False
            with patch.object(sco, "CaptureConsentModal") as modal_mock, \
                 patch.object(overlay, "_run_mcq_capture_cycle") as mcq_cycle_mock:
                overlay.trigger_mcq_analysis()
                self.assertFalse(modal_mock.called)
                self.assertTrue(overlay.has_capture_consent)
                self.assertEqual(overlay.active_tab_var.get(), "MCQs")
                start = time.time()
                while not mcq_cycle_mock.called and (time.time() - start) < 1.0:
                    overlay.update()
                    time.sleep(0.02)
                self.assertTrue(mcq_cycle_mock.called)

            # Alt+7 shares screen & analyzes Code immediately without opening CaptureConsentModal
            overlay.has_capture_consent = False
            with patch.object(sco, "CaptureConsentModal") as modal_mock, \
                 patch.object(overlay, "_run_capture_cycle") as code_cycle_mock:
                overlay.switch_to_code_editor()
                self.assertFalse(modal_mock.called)
                self.assertTrue(overlay.has_capture_consent)
                self.assertEqual(overlay.active_tab_var.get(), "Code")
                start = time.time()
                while not code_cycle_mock.called and (time.time() - start) < 1.0:
                    overlay.update()
                    time.sleep(0.02)
                code_cycle_mock.assert_called_with(force_extract=True, force_regenerate=False)

            # Queued switch when another analysis is already in flight
            overlay._analysis_in_flight = True
            overlay._cancel_event.clear()
            overlay.trigger_mcq_analysis()
            self.assertEqual(overlay._pending_hotkey_mode, "mcq")
            self.assertTrue(overlay._cancel_event.is_set())
            overlay._analysis_in_flight = False
        finally:
            overlay.close_overlay()


if __name__ == "__main__":
    unittest.main()
