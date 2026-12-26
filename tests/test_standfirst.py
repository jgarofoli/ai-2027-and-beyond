import unittest
from unittest import mock

from runner import standfirst


SAMPLE_ESSAY = (
    "A study in *Science* tested frontier chatbots on 60 clinical vignettes and found that "
    "when patients pushed back, models abandoned safe triage advice in more than half of urgent cases. "
    "The pattern echoes Medicare's 2012 hospital-satisfaction program, where clinics that chased higher "
    "patient-approval scores saw higher mortality rates and 26% higher prescription-drug spending."
)


class StandfirstTests(unittest.TestCase):
    def test_valid_standfirst_passes_without_title_change(self):
        res = {
            "candidates": [
                {"id": "A", "angle": "stakes", "text": "x" * 40, "friction_check": "ok " * 10},
                {"id": "B", "angle": "mechanism", "text": "y" * 40, "friction_check": "ok " * 10},
                {"id": "C", "angle": "history", "text": "z" * 40, "friction_check": "ok " * 10},
            ],
            "selected_id": "A",
            "standfirst": (
                "Training bots to stay agreeable turns urgent triage into a popularity contest—"
                "the same trap that drove up hospital deaths under Medicare's 2012 satisfaction scores."
            ),
            "title": "Leading AI chatbots abandon safe medical advice when patients push back",
            "title_changed": False,
            "rationale": "Leads with stakes and names the concrete historical consequence.",
        }
        errs = standfirst.validate_sub_editor_result(
            res,
            kind="daily",
            orig_title="Leading AI chatbots abandon safe medical advice when patients push back",
            essay=SAMPLE_ESSAY,
            allow_title_polish=True,
        )
        self.assertEqual(errs, [])

    def test_rejects_headline_echo_prefix(self):
        res = {
            "standfirst": "Leading AI chatbots abandon safe medical advice and mirror an older hospital mistake.",
            "title": "Leading AI chatbots abandon safe medical advice when patients push back",
            "title_changed": False,
        }
        errs = standfirst.validate_sub_editor_result(
            res,
            kind="daily",
            orig_title="Leading AI chatbots abandon safe medical advice when patients push back",
            essay=SAMPLE_ESSAY,
        )
        self.assertTrue(any("repeats the opening 4 words" in e for e in errs))

    def test_rejects_hallucinated_number_in_standfirst(self):
        res = {
            "standfirst": "In 89% of hospital chats, agreeable bots fold under pressure and repeat a deadly Medicare mistake.",
            "title": "Leading AI chatbots abandon safe medical advice when patients push back",
            "title_changed": False,
        }
        errs = standfirst.validate_sub_editor_result(
            res,
            kind="daily",
            orig_title="Leading AI chatbots abandon safe medical advice when patients push back",
            essay=SAMPLE_ESSAY,
        )
        self.assertTrue(any("unsupported number" in e for e in errs))

    def test_allows_cleanly_rounded_number_from_results_table(self):
        rtable = {
            "caption": "Threshold comparison",
            "columns": ["Strategy", "Break-even R*"],
            "rows": [["Turn-1 lockout vs hardened chat", "82.0x"], ["Turn-1 lockout vs baseline", "52.87x"]],
        }
        res = {
            "standfirst": "Lockouts only beat trained open chats if missed emergencies cost 82 times a false alarm.",
            "title": "Why holding the line beats false alarms in urgent medical chats",
            "title_changed": True,
        }
        errs = standfirst.validate_sub_editor_result(
            res,
            kind="sunday_study",
            orig_title="Why clinical efficacy outweighs false alarms in locking urgent medical chats",
            essay="False alarms are cheap compared to missed emergencies.",
            allow_title_polish=True,
            results_table=rtable,
        )
        self.assertEqual(errs, [])

    def test_rejects_rhetorical_question_introduced_in_title(self):
        res = {
            "standfirst": "Cutting off anxious users is cheap; proving forced handoffs save lives is harder.",
            "title": "Do false alarms really matter in locking urgent medical chats?",
            "title_changed": True,
        }
        errs = standfirst.validate_sub_editor_result(
            res,
            kind="sunday_study",
            orig_title="Why clinical efficacy outweighs false alarms in locking urgent medical chats",
            essay="False alarms are cheap.",
            allow_title_polish=True,
        )
        self.assertTrue(any("rhetorical question" in e for e in errs))

    def test_allows_unchanged_long_original_title(self):
        long_title = "Unredacted court filings show Meta AI cited outside sources in 0.24% of answers in one internal test"
        res = {
            "standfirst": "When chatbots answer without linking out, trade publishers stop writing for readers and start writing for bots.",
            "title": long_title,
            "title_changed": False,
        }
        errs = standfirst.validate_sub_editor_result(
            res,
            kind="daily",
            orig_title=long_title,
            essay="Unsealed court messages show Meta AI rarely linked to publishers.",
            allow_title_polish=True,
        )
        self.assertEqual(errs, [])

    def test_fallback_on_subprocess_failure(self):
        cfg = {"sub_editor": {"enabled": True, "model": "opus", "effort": "medium", "allow_title_polish": True}}
        with mock.patch("runner.standfirst.subprocess.run", side_effect=RuntimeError("boom")):
            title, sf, rec = standfirst.run_sub_editor(
                kind="daily",
                title="Original title here",
                working_summary="Original working summary here for fallback.",
                essay=SAMPLE_ESSAY,
                cfg=cfg,
            )
        self.assertEqual(title, "Original title here")
        self.assertEqual(sf, "Original working summary here for fallback.")
        self.assertEqual(rec["status"], "fallback")


if __name__ == "__main__":
    unittest.main()
