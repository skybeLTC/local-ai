"""Offline checks for the default filter on native OpenCode exports."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest


filter_metadata = runpy.run_path(str(Path(__file__).with_name("opencode-export-session")))["filter_metadata"]


def assistant(*parts):
    return {"type": "assistant", "id": "msg_step", "sessionID": "ses_root", "content": list(parts),
            "native": {"responseId": "response"}, "agent": "helper", "time": {"created": 1},
            "model": {"providerID": "fixture", "id": "model", "variant": "high"},
            "tokens": {"input": 2, "cache": {"read": 0}}, "cost": 0.1}


def tool(name, output, metadata, **inputs):
    return {"type": "tool", "id": "call_1", "name": name, "time": {"created": 2},
            "native": {"openai": {"itemId": "tool_item"}},
            "state": {"status": "completed", "input": inputs, "metadata": metadata,
                      "content": [{"type": "text", "text": output}]}}


class ExportFilterTests(unittest.TestCase):
    def check_messages(self, messages, expected):
        info = {"id": "ses_root", "projectID": "proj", "location": {}, "time": {"created": 0},
                "agent": "agent", "model": {"id": "m"}, "cost": 0, "tokens": {"input": 0}}
        source = {"info": info, "messages": messages, "extra": {"signature": "keep"}}
        # Equality of serialized fixtures also checks key order and JSON value types.
        before = json.dumps(source)
        wanted = json.dumps({**source, "messages": expected})
        result = filter_metadata(source)
        self.assertEqual(json.dumps(source), before)
        self.assertEqual(json.dumps(result), wanted)
        self.assertEqual(json.dumps(filter_metadata(result)), wanted)

    def unchanged(self, *parts):
        messages = [assistant(*parts)]
        self.check_messages(messages, messages)

    def check_metadata(self, part, expected):
        kept = deepcopy(part)
        if expected is None:
            del kept["state"]["metadata"]
        else:
            kept["state"]["metadata"] = expected
        self.check_messages([assistant(part)], [assistant(kept)])

    def test_reasoning_keeps_empty_text_and_shared_id_in_place(self):
        first = {"type": "reasoning", "text": "", "time": {"created": 3},
                 "native": {"openai": {"itemId": "r", "reasoningEncryptedContent": "opaque", "phase": "a"}}}
        second = {"type": "reasoning", "text": "visible", "native": {"openai": {"itemId": "r"}}}
        flat = {"type": "reasoning", "text": "more",
                "native": {"itemId": "s", "reasoningEncryptedContent": "opaque", "phase": "b"}}
        last = {"type": "text", "text": "done", "native": {"itemId": "t"}}
        expected = assistant({**first, "native": {"openai": {"itemId": "r", "phase": "a"}}}, second,
                             {**flat, "native": {"itemId": "s", "phase": "b"}}, last)
        self.check_messages([assistant(first, second, flat, last)], [expected])

    def test_signatures_and_opaque_anthropic_data(self):
        base = {"type": "reasoning", "text": "keep"}
        caller = {"caller": {"type": "direct"}}
        for field in ("signature", "redactedData"):
            with self.subTest(field=field):
                fields = {field: "opaque", **caller}
                self.check_messages(
                    [assistant({**base, "native": fields}, {**base, "native": {"anthropic": fields}})],
                    [assistant({**base, "native": caller}, {**base, "native": {"anthropic": caller}})])

    def test_only_prune_objects_emptied_by_filtering(self):
        part = {"type": "reasoning", "text": ""}
        self.check_messages([assistant({**part, "native": {"anthropic": {"signature": "opaque"}}})],
                            [assistant(part)])
        self.unchanged({**part, "native": {}}, {**part, "native": {"openai": {}, "anthropic": {}}},
                       tool("bash", "", {}))
        self.check_metadata(tool("bash", "ok", {"output": "ok"}), None)

    def test_unknown_paths_and_non_string_fields(self):
        fields = {"signature": "keep", "reasoningEncryptedContent": "keep"}
        self.unchanged({"type": "future", "native": fields}, {"type": "text", "native": fields, "text": "x"},
                       {"type": "reasoning", "text": "", "native": {"other": fields, "signature": {"id": "k"},
                        "openai": {"reasoningEncryptedContent": None}, "anthropic": {"signature": False}}})
        future = {"type": "future", "time": {}, "content": [{"type": "reasoning", "native": fields}]}
        self.check_messages([future], [future])

    def test_original_references_errors_and_non_assistant_events(self):
        events = [
            {"id": "msg_prompt", "type": "user", "text": "prompt", "time": {"created": 0}},
            {"type": "model-switched", "model": {"id": "next"}, "previous": {"id": "prior"}},
            assistant(tool("task", "ses_child", {"parentSessionId": "ses_root", "sessionId": "ses_child",
                            "model": {"providerID": "p", "modelID": "m"}}, task_id="ses_child"),
                      tool("shell", "done", {"shellID": "shell"})),
            {"type": "synthetic", "metadata": {"jobID": "shell", "shellID": "shell", "childID": "ses_child"}},
            {"type": "compaction", "status": "completed", "summary": "summary", "model": {"id": "m"},
             "cost": 1, "tokens": {"input": 5}, "metadata": {"keepID": "msg_prompt"}},
            {"type": "idle", "outcome": "failed", "time": {"created": 4}, "error": {"message": "keep"}},
        ]
        self.check_messages(events, events)

    def test_native_compaction_keeps_window_order_ids_and_other_payloads(self):
        checkpoint = {"type": "compaction", "id": "checkpoint", "provider": "openai", "encrypted": "opaque"}
        part = {"type": "reasoning", "text": "summary", "encrypted": "opaque",
                "providerMetadata": {"openai": {"itemId": "r", "reasoningEncryptedContent": "opaque"},
                                     "anthropic": {"signature": "opaque"}, "future": {"signature": "keep"}}}
        attachment = {"type": "media", "encrypted": "keep", "media": {"data": "keep"}}
        window = [{"role": "user", "content": [attachment]},
                  {"role": "assistant", "content": [checkpoint, part, attachment, {"type": "future"}]}]
        msg = {"type": "compaction", "status": "completed", "native": {"messages": window}, "summary": ""}
        expected = deepcopy(msg)
        content = expected["native"]["messages"][1]["content"]
        del content[0]["encrypted"], content[1]["encrypted"]
        content[1]["providerMetadata"] = {"openai": {"itemId": "r"}, "future": {"signature": "keep"}}
        self.check_messages([msg], [expected])
        failed = {**msg, "status": "failed", "error": {"message": "keep"}}
        self.check_messages([failed], [failed])

    def test_read_exact_range_and_first_twenty_lines(self):
        lines = ["line " + str(i) for i in range(21)] + ["", "中文  "]
        output = "<content>\n" + "\n".join(f"{i}: {v}" for i, v in enumerate(lines, 7)) + "\n\n(end)"
        display = {"type": "file", "path": "file", "lineStart": 7, "lineEnd": 29, "truncated": True}
        meta = {"preview": "\n".join(lines[:20]), "display": {**display, "text": "\n".join(lines)}, "loaded": []}
        self.check_metadata(tool("read", output, meta), {"display": display, "loaded": []})

    def test_read_ambiguous_or_inconsistent_range(self):
        display = {"type": "file", "lineStart": 3, "lineEnd": 3, "text": "hello"}
        for output in ("<content>\n4: hello\n\n", "<content>\n3: hello \n\n", "<content>\n3: hello\n",
                       "<content>\n3: hello\n\n<content>\n"):
            self.unchanged(tool("read", output, {"preview": "different", "display": display}))
        for fields in ({"lineEnd": 4}, {"lineStart": False}, {"lineStart": "3"}):
            self.unchanged(tool("read", "<content>\n3: hello\n\n", {"display": {**display, **fields}}))
        self.check_metadata(tool("read", "other", {"preview": "hello", "display": display}), {"display": display})

    def test_directory_entries_survive(self):
        display = {"type": "directory", "entries": ["a", "b"], "offset": 1}
        self.check_metadata(tool("read", "list", {"display": display, "preview": "a\nb"}), {"display": display})
        self.unchanged(tool("read", "list", {"display": display, "preview": "b\na"}))

    def test_bash_exact_output_including_trailing_newline(self):
        extra = {"outputPath": "log", "exit": 0, "truncated": False}
        self.check_metadata(tool("bash", "ok\n", {"output": "ok\n", **extra}), extra)
        self.unchanged(tool("bash", "ok\n", {"output": "ok", **extra}),
                       tool("bash", "short", {"output": "full", "truncated": True}))

    def test_patch_order_and_final_newline(self):
        files = [{"patch": "a", "file": "first"}, {"patch": "b", "file": "second"}]
        self.check_metadata(tool("apply_patch", "ok", {"diff": "a\nb\n", "files": files}), {"files": files})
        for diff in ("a\nb", "b\na\n", "a\n\nb\n"):
            self.unchanged(tool("apply_patch", "ok", {"diff": diff, "files": files}))
        self.unchanged(tool("apply_patch", "ok", {"diff": "a\n", "files": [{"patch": "a"}, {}]}))

    def test_todos_require_known_fields_input_and_exact_output(self):
        todos = [{"content": "一", "status": "done", "priority": "high"}]
        text = json.dumps(todos, ensure_ascii=False, indent=2)
        other_order = [dict(reversed(list(todos[0].items())))]
        self.check_metadata(tool("todowrite", text, {"todos": todos}, todos=other_order), None)
        self.unchanged(tool("todowrite", text, {"todos": todos}, todos=[]),
                       tool("todowrite", text + "\n", {"todos": todos}, todos=todos))
        linked = [{**todos[0], "id": "ref"}]
        self.unchanged(tool("todowrite", json.dumps(linked, ensure_ascii=False, indent=2),
                            {"todos": linked}, todos=linked))

    def test_no_cross_call_or_unrecognized_filtering(self):
        skill = tool("skill", "text", {"output": "text", "signature": "keep"})
        self.unchanged(skill, {**skill, "id": "call_2"}, tool("custom", "same", {"output": "same"}),
                       tool("bash", "one", {"output": "two"}), tool("bash", "two", {"output": "one"}))

    def test_failed_pending_and_multi_part_outputs(self):
        for status in ("error", "running", "streaming"):
            part = tool("bash", "message", {"output": "message"}, signature="keep")
            part["state"].update(status=status, error={"message": "message"})
            self.unchanged(part)
        for content in ([], [{"type": "media", "text": "x"}], [{"type": "text", "text": "x"}, {"type": "media"}]):
            part = tool("bash", "x", {"output": "x"})
            part["state"]["content"] = content
            self.unchanged(part)


if __name__ == "__main__":
    unittest.main()
