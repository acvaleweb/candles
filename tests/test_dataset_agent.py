"""Offline tests of the dataset agent: a scripted API, and the real sandbox."""
import contextlib
import http.server
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("candles_dataset_agent", Path(__file__).resolve().parents[1]/"dataset_agent.py")
agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent)

needs_landlock = unittest.skipUnless(agent.landlock_abi(), "this kernel has no Landlock")
CSV = "date,value\\n2025-01-03,4.5\\n2025-01-01,4.25\\n"
MAKE = "printf '%s' > rates.csv" % CSV
FINISH = dict(file="rates.csv", name="rates", description="The policy rate.")


def call(tool, /, **arguments):
    return calls((tool, arguments))


def calls(*pairs):
    """One reply with one or more tool calls."""
    return {"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
        {"id": "id-%s" % tool, "type": "function", "function": {"name": tool, "arguments": json.dumps(arguments)}}
        for tool, arguments in pairs]}}]}


def said(text):
    return {"choices": [{"message": {"role": "assistant", "content": text}}]}


def card(model, tools=True, **extra):
    return dict(id=model, capabilities=dict(completion_chat=True, function_calling=tools), **extra)


class Script:
    """Answers API calls in order; an ApiError in the script is raised."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, base, key, path, body):
        self.calls.append(dict(base=base, key=key, path=path, body=json.loads(json.dumps(body))))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class PlainBox(agent.Sandbox):
    """The sandbox's interface without confinement, for tests of the agent's logic."""

    def run(self, argv, data=None):
        done = subprocess.run(argv, cwd=self.directory, env=self.environment, input=data,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return done.returncode, done.stdout


class Base(unittest.TestCase):
    def folder(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        work = Path(folder.name)/"work"
        work.mkdir()
        return folder.name, str(work)

    def make(self, post, model="model-a", reasoning="", max_steps=264):
        folder, work = self.folder()
        self.status, self.sleeps = [], []
        return agent.Agent("the request", agent.Mistral("secret-key", post=post), model, PlainBox(work), folder,
                           "my key", reasoning, max_steps, report=self.status.append,
                           sleep=self.sleeps.append, today="2026-01-01")


@needs_landlock
class TheSandbox(Base):
    def setUp(self):
        self.root, self.work = self.folder()
        self.outside = Path(self.root)/"outside.txt"
        self.outside.write_text("SECRET\n")
        self.box = agent.Sandbox(self.work)

    def shell(self, command):
        status, output = self.box.run(["/bin/sh", "-c", command])
        return status, output.decode("utf-8", "replace")

    def test_it_works_inside_its_directory(self):
        status, output = self.shell("mkdir -p a/b && echo hi > a/b/c.txt && mv a/b/c.txt d.txt && sed -i s/hi/ok/ d.txt && cat d.txt && pwd")
        self.assertEqual(status, 0, output)
        self.assertEqual(output.split(), ["ok", self.work])

    def test_it_reads_and_writes_nothing_else(self):
        self.box.verify(str(self.outside))
        for command in ("cat %s" % self.outside, "ls %s" % self.root, "ls ~/..", "ls /tmp", "ls /home",
                        "cat /etc/passwd", "echo x > %s" % self.outside, "echo x > /tmp/candles-sandbox-test",
                        "touch /usr/bin/candles-sandbox-test", "cat /proc/$PPID/environ",
                        "ln -s %s link && cat link" % self.outside):
            status, output = self.shell(command)
            self.assertNotEqual(status, 0, command)
            self.assertNotIn("SECRET", output, command)
        self.assertEqual(self.outside.read_text(), "SECRET\n")
        self.assertFalse(Path("/tmp/candles-sandbox-test").exists())

    def test_verify_notices_a_sandbox_that_does_not_hold(self):
        box = PlainBox(self.work)
        with self.assertRaisesRegex(agent.AgentFailure, "did not hold"):
            box.verify(str(self.outside))

    def test_vanilla_python_and_nothing_installed(self):
        status, output = self.shell("python3 -c 'import json, csv, urllib.request, ssl, gzip, zipfile, html.parser, sqlite3; print(1 + 1)'")
        self.assertEqual((status, output.strip()), (0, "2"), output)
        for name in ("pip", "ensurepip", "setuptools", "yfinance", "requests", "numpy"):
            status, output = self.shell("python3 -c 'import %s'" % name)
            self.assertNotEqual(status, 0, name)
        status, output = self.shell("python3 -m pip --version")
        self.assertNotEqual(status, 0, output)

    def test_it_inherits_no_secret_and_nothing_of_the_helper(self):
        with patch.dict(os.environ, {"MISTRAL_API_KEY": "SECRET-ENV", "CANDLES_X": "SECRET-ENV"}):
            status, output = self.shell("env")
        self.assertEqual(status, 0)
        self.assertNotIn("SECRET-ENV", output)
        self.assertIn("HOME=" + self.work, output)

    def test_a_link_cannot_make_the_helper_read_or_write_outside(self):
        self.shell("ln -s %s link.csv" % self.outside)
        with self.assertRaisesRegex(agent.ToolError, "cannot read"):
            self.box.read("link.csv")
        with self.assertRaisesRegex(agent.ToolError, "cannot write"):
            self.box.write("link.csv", b"overwritten")
        self.assertEqual(self.outside.read_text(), "SECRET\n")

    def test_delivering_a_link_to_a_secret_fails(self):
        self.shell("ln -s %s link.csv" % self.outside)
        a = agent.Agent("r", agent.Mistral("k", post=Script()), "m", self.box, self.root, report=lambda text: None)
        with self.assertRaisesRegex(agent.ToolError, "cannot read"):
            a.tool_finish("link.csv", "x", "d")
        self.assertIsNone(a.path)

    def test_what_a_command_leaves_running_is_killed(self):
        seconds = 100000 + os.getpid()      # A command line nothing else on the machine has.
        start = time.monotonic()
        status, _ = self.shell("sleep %d > /dev/null 2>&1 &" % seconds)
        self.assertEqual(status, 0)
        self.assertLess(time.monotonic() - start, 20)
        found = subprocess.run(["pgrep", "-f", "^sleep %d$" % seconds], capture_output=True, text=True).stdout
        self.assertEqual(found.strip(), "")

    def test_a_python_without_the_venv_packages_from_a_venv(self):
        # The helper may run from any interpreter; commands get the real one.
        self.assertNotIn("venv", self.box.environment["PATH"])
        self.assertNotIn(sys.prefix if sys.prefix != sys.base_prefix else "\0", self.box.readable)

    def test_removing_a_directory_made_hard_to_remove(self):
        self.shell("mkdir -p locked/in && chmod 000 locked/in && chmod 000 locked && ln -s %s out" % self.outside)
        agent.remove_tree(self.work)
        self.assertFalse(Path(self.work).exists())
        self.assertEqual(self.outside.read_text(), "SECRET\n")


class NoLandlock(unittest.TestCase):
    def test_without_landlock_it_refuses_to_run(self):
        with patch.object(agent, "landlock_abi", return_value=0):
            with self.assertRaisesRegex(agent.AgentFailure, "will not run"):
                agent.build_dataset(agent.Mistral("k", post=Script()), "m", "", "n", 5, "request")


class Vendor(unittest.TestCase):
    def test_no_model_name_is_written_in_the_program(self):
        source = Path(agent.__file__).read_text()
        self.assertNotRegex(source, r"(mistral|magistral|devstral|codestral|ministral)-[a-z0-9]")

    def test_models_come_from_the_vendor_and_can_be_used_with_tools(self):
        script = Script({"data": [card("zeta"), card("good"), card("embed", tools=False),
                                  card("old", deprecation="2020-01-01T00:00:00Z"),
                                  card("later", deprecation="2999-01-01T00:00:00Z"),
                                  card("gone", archived=True), card("good"), "junk"]})
        self.assertEqual(agent.Mistral("k", post=script).models(), ["good", "later", "zeta"])
        self.assertEqual((script.calls[0]["key"], script.calls[0]["path"], script.calls[0]["body"]), ("k", "/models", None))

    def lines(self, script):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            agent.list_models(agent.Mistral("k", post=script))
        return output.getvalue().splitlines()

    def test_list_protocol_and_hostile_names(self):
        self.assertEqual(self.lines(Script({"data": [card("a\x1b[2J\nMODELS_END"), card("b")]})),
                         ["ITEM a [2J MODELS_END", "ITEM b", "ITEMS_END"])

    def test_list_failures_are_reported(self):
        with self.assertRaisesRegex(agent.AgentFailure, "refused the key.*Agent key"):
            self.lines(Script(agent.ApiError(401, "no")))
        with self.assertRaisesRegex(agent.AgentFailure, "no model"):
            self.lines(Script({"data": [card("embed", tools=False)]}))

    def test_complete_translates_to_and_from_the_vendor(self):
        script = Script({"choices": [{"message": {"content": [{"type": "text", "text": "hi"}], "tool_calls": [
            {"id": "c", "function": {"name": "t", "arguments": "{}"}}]}}]})
        reply = agent.Mistral("k", post=script).complete("m", [
            {"role": "user", "text": "q"},
            {"role": "assistant", "text": "", "calls": [{"id": "c0", "name": "t", "arguments": "{}"}]},
            {"role": "tool", "call_id": "c0", "name": "t", "text": "r"}],
            [{"name": "t", "description": "d", "parameters": {}}])
        self.assertEqual(reply, {"text": "hi", "calls": [{"id": "c", "name": "t", "arguments": "{}"}]})
        body = script.calls[0]["body"]
        self.assertEqual(script.calls[0]["path"], "/chat/completions")
        self.assertEqual(body["model"], "m")
        self.assertNotIn("reasoning_effort", body)
        self.assertEqual(body["tools"], [{"type": "function", "function": {"name": "t", "description": "d", "parameters": {}}}])
        self.assertEqual(body["messages"], [
            {"role": "user", "content": "q"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c0", "type": "function", "function": {"name": "t", "arguments": "{}"}}]},
            {"role": "tool", "name": "t", "tool_call_id": "c0", "content": "r"}])

    def test_reasoning_levels_come_from_the_model_card(self):
        cards = {"data": [card("thinks", aliases=["thinks-alias"]), card("plain")]}
        cards["data"][0]["capabilities"]["reasoning"] = True
        vendor = agent.Mistral("k", post=Script(cards, cards, cards, cards))
        self.assertEqual(vendor.reasoning_levels("thinks"), list(agent.Mistral.REASONING))
        self.assertEqual(vendor.reasoning_levels("thinks-alias"), list(agent.Mistral.REASONING))
        self.assertEqual(vendor.reasoning_levels("plain"), [])
        self.assertEqual(vendor.reasoning_levels("unknown"), [])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            agent.list_reasoning(agent.Mistral("k", post=Script(cards)), "thinks")
        self.assertEqual(output.getvalue().splitlines()[-2:], ["ITEM max", "ITEMS_END"])
        with self.assertRaisesRegex(agent.AgentFailure, "does not list reasoning levels for plain"):
            agent.list_reasoning(agent.Mistral("k", post=Script(cards)), "plain")

    def test_real_http_call_format_and_key_not_echoed(self):
        with patch.object(agent.API_OPENER, "open", return_value=Answer(b'{"ok": 1}')) as opener:
            self.assertEqual(agent.api_request("https://x/v1", "k", "/chat/completions", {"a": 1}), {"ok": 1})
        request = opener.call_args.args[0]
        self.assertEqual((request.get_method(), request.full_url), ("POST", "https://x/v1/chat/completions"))
        self.assertEqual(request.get_header("Authorization"), "Bearer k")
        with patch.object(agent.API_OPENER, "open", return_value=Answer(b'{"data": []}')) as opener:
            agent.api_request("https://x/v1", "k", "/models", None)
        self.assertEqual((opener.call_args.args[0].get_method(), opener.call_args.args[0].data), ("GET", None))
        error = urllib.error.HTTPError("u", 401, "no", {"Retry-After": "3"}, io.BytesIO(b'{"message": "bad key sekret"}'))
        with patch.object(agent.API_OPENER, "open", side_effect=error):
            with self.assertRaises(agent.ApiError) as caught:
                agent.api_request("https://x/v1", "sekret", "/x", {})
        self.assertEqual((caught.exception.status, caught.exception.detail), (401, "bad key ***"))

    def test_a_redirect_never_carries_the_key_elsewhere(self):
        hits = []

        class Elsewhere(http.server.BaseHTTPRequestHandler):
            def do_GET(handler):
                hits.append(handler.headers.get("Authorization"))
                handler.send_response(200)
                handler.send_header("Content-Length", "2")
                handler.end_headers()
                handler.wfile.write(b"{}")

            def log_message(handler, *args):
                pass

        other = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Elsewhere)

        class Redirector(Elsewhere):
            def do_GET(handler):
                handler.send_response(302)
                handler.send_header("Location", "http://127.0.0.1:%d/stolen" % other.server_port)
                handler.send_header("Content-Length", "0")
                handler.end_headers()

        first = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Redirector)
        for server in (other, first):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        with self.assertRaises(agent.ApiError) as caught:
            agent.api_request("http://127.0.0.1:%d/v1" % first.server_port, "sekret", "/models", None)
        self.assertEqual(caught.exception.status, 302)
        self.assertEqual(hits, [])

    def test_the_key_only_goes_to_https_or_this_machine(self):
        for url in ("https://api.example/v1", "http://127.0.0.1:8080/v1", "http://localhost/v1"):
            self.assertEqual(agent.checked_base(url), url)
        for url in ("http://api.example/v1", "ftp://x/", "http://127.0.0.1.evil.example/", "garbage", ""):
            with self.assertRaises(agent.AgentFailure, msg=url):
                agent.checked_base(url)
        with patch.dict(agent.os.environ, {"CANDLES_MISTRAL_API_BASE": "http://evil.example/v1"}):
            with self.assertRaisesRegex(agent.AgentFailure, "Refusing"):
                agent.Mistral("k")


class CommandLine(unittest.TestCase):
    def run_helper(self, *arguments, key=b"k\n"):
        return subprocess.run([sys.executable, agent.__file__, *arguments], input=key, capture_output=True, timeout=20)

    def test_unknown_vendor_and_usage_and_missing_key(self):
        self.assertIn(b"ERR This version does not support the vendor nope", self.run_helper("models", "nope").stdout)
        self.assertIn(b"ERR usage", self.run_helper("models").stdout)
        self.assertIn(b"ERR usage", self.run_helper("build", "mistral", "", "", "n", "264", "request").stdout)
        self.assertIn(b"ERR usage", self.run_helper("build", "mistral", "m", "", "n", "0", "request").stdout)
        self.assertIn(b"ERR No API key", self.run_helper("models", "mistral", key=b"").stdout)

    def test_vendors_match_the_program(self):
        source = (Path(agent.__file__).parent/"agent_keys.c").read_text()
        table = re.search(r"agent_vendors\[\] = \{(.*?)\};", source, re.S)[1]
        self.assertEqual(set(re.findall(r'\{ "(\w+)"', table)), set(agent.VENDORS))


class Calls(Base):
    def test_the_chosen_key_and_model_are_used(self):
        script = Script(call("give_up", reason="nope"))
        with self.assertRaises(agent.GaveUp):
            self.make(script).run()
        self.assertEqual((script.calls[0]["key"], script.calls[0]["body"]["model"]), ("secret-key", "model-a"))

    def test_a_refused_model_is_binding_and_says_what_to_do(self):
        script = Script(agent.ApiError(400, "Invalid model: model-a"))
        with self.assertRaisesRegex(agent.AgentFailure, "refused model-a.*Agent model"):
            self.make(script).run()
        self.assertEqual(len(script.calls), 1)

    def test_a_refused_key_says_what_to_do(self):
        with self.assertRaisesRegex(agent.AgentFailure, "refused the key.*Agent key"):
            self.make(Script(agent.ApiError(403, "Forbidden"))).run()

    def test_rate_limit_retries_then_reports(self):
        limit = agent.ApiError(429, "slow down", "7")
        with self.assertRaisesRegex(agent.AgentFailure, "rate limit"):
            self.make(Script(limit, limit, limit)).run()
        self.assertEqual(self.sleeps, [7.0, 7.0])

    def test_temporary_failures_recover(self):
        script = Script(agent.ApiError(503, "busy"), agent.ApiError(None, "network"), call("give_up", reason="nope"))
        with self.assertRaisesRegex(agent.GaveUp, "nope"):
            self.make(script).run()
        self.assertEqual(self.sleeps, [2.0, 4.0])


class Delivery(unittest.TestCase):
    def test_rows_are_sorted_and_the_header_optional(self):
        self.assertEqual(agent.parse_dataset("date,value\n2025-01-02,2\n\n2025-01-01,1.5\n"),
                         [("2025-01-01", 1.5), ("2025-01-02", 2.0)])
        self.assertEqual(agent.parse_dataset("2025-01-01,1\n"), [("2025-01-01", 1.0)])

    def test_anything_candles_cannot_read_is_refused(self):
        for bad in ("date,value\n", "", "2025-02-30,1\n", "01/02/2025,1\n", "20250102,1\n", "2025-01,1\n", "2025-01-01\n",
                    "2025-01-01,1,2\n", "2025-01-01,abc\n", "2025-01-01,inf\n", "2025-01-01,nan\n", "2025-01-01,1,5\n",
                    "date;value\n2025-01-01;1\n"):
            with self.assertRaises(agent.ToolError, msg=repr(bad)):
                agent.parse_dataset(bad)

    def test_two_values_on_one_date(self):
        with self.assertRaisesRegex(agent.ToolError, "two different values"):
            agent.parse_dataset("2025-01-01,1\n2025-01-01,2\n")
        self.assertEqual(agent.parse_dataset("2025-01-01,1\n2025-01-01,1.0\n"), [("2025-01-01", 1.0)])

    def test_names_cannot_leave_the_folder(self):
        self.assertEqual(agent.safe_name("../../etc/passwd"), "etc_passwd")
        self.assertEqual(agent.safe_name("///"), "dataset")


class Loop(Base):
    def test_commands_keep_their_files_and_finish_delivers(self):
        script = Script(call("run_command", command=MAKE), call("run_command", command="wc -l rates.csv"), call("finish", **FINISH))
        a = self.make(script)
        a.run()
        self.assertEqual(Path(a.path).read_text(), "date,value\n2025-01-01,4.25\n2025-01-03,4.5\n")
        self.assertEqual(a.summary, "2 rows, 2025-01-01 to 2025-01-03")
        self.assertEqual(a.description, "The policy rate.")
        sources = Path(a.path).with_suffix(".sources.txt").read_text()
        self.assertIn("Command: " + MAKE, sources)
        self.assertIn("Command: wc -l rates.csv", sources)
        self.assertIn("Mistral model-a (key: my key, reasoning: model default)", sources)
        self.assertNotIn("secret-key", sources)
        tool = script.calls[2]["body"]["messages"][-1]
        self.assertEqual((tool["role"], tool["tool_call_id"], tool["name"]), ("tool", "id-run_command", "run_command"))
        self.assertEqual(json.loads(tool["content"]), {"exit_status": 0, "output": "3 rates.csv\n"})

    def test_the_result_is_outside_the_working_directory(self):
        a = self.make(Script(calls(("run_command", dict(command=MAKE)), ("finish", FINISH))))
        a.run()
        self.assertEqual(Path(a.path).parent, Path(a.sandbox.directory).parent)

    def test_failing_commands_report_their_status(self):
        script = Script(call("run_command", command="echo oops; exit 3"), call("give_up", reason="stop"))
        with self.assertRaises(agent.GaveUp):
            self.make(script).run()
        self.assertEqual(json.loads(script.calls[1]["body"]["messages"][-1]["content"]), {"exit_status": 3, "output": "oops\n"})

    def test_long_output_stays_in_a_file(self):
        script = Script(call("run_command", command="python3 -c 'print(\"x\" * 100000)'"),
                        call("run_command", command="wc -c command-output-1.txt"), call("give_up", reason="stop"))
        with self.assertRaises(agent.GaveUp):
            self.make(script).run()
        first = json.loads(script.calls[1]["body"]["messages"][-1]["content"])
        self.assertLess(len(first["output_start"]) + len(first["output_end"]), 40000)
        self.assertIn("command-output-1.txt", first["note"])
        self.assertIn("100001 command-output-1.txt", script.calls[2]["body"]["messages"][-1]["content"])

    def test_the_description_is_held_to_30_words(self):
        script = Script(call("run_command", command=MAKE),
                        call("finish", file="rates.csv", name="r", description=" ".join(["word"] * 31)),
                        call("finish", file="rates.csv", name="r", description=" ".join(["word"] * 30)))
        a = self.make(script)
        a.run()
        self.assertIn("31 words", script.calls[2]["body"]["messages"][-1]["content"])
        self.assertEqual(len(a.description.split()), 30)

    def test_a_bad_file_goes_back_to_the_model(self):
        script = Script(call("finish", **FINISH), call("run_command", command="echo 'date;value' > rates.csv"),
                        call("finish", **FINISH), call("give_up", reason="stop"))
        a = self.make(script)
        with self.assertRaises(agent.GaveUp):
            a.run()
        self.assertIn("cannot read", script.calls[1]["body"]["messages"][-1]["content"])
        self.assertIn("date,value", script.calls[3]["body"]["messages"][-1]["content"])
        self.assertIsNone(a.path)

    def test_stated_sources_are_recorded_as_stated(self):
        finish = dict(FINISH, sources=["https://example.org/rates.csv"])
        a = self.make(Script(calls(("run_command", dict(command=MAKE)), ("finish", finish))))
        a.run()
        self.assertIn("Source, as stated by the model: https://example.org/rates.csv",
                      Path(a.path).with_suffix(".sources.txt").read_text())

    def test_giving_up_is_the_models_decision(self):
        a = self.make(Script(call("give_up", reason="Nobody publishes this.")))
        with self.assertRaisesRegex(agent.GaveUp, "Nobody publishes this"):
            a.run()
        self.assertIsNone(a.path)

    def test_a_reply_without_tools_gets_asked_to_carry_on(self):
        script = Script(said("I will now look for it."), calls(("run_command", dict(command=MAKE)), ("finish", FINISH)))
        self.make(script).run()
        messages = script.calls[1]["body"]["messages"]
        self.assertEqual(messages[-2]["content"], "I will now look for it.")
        self.assertIn("give_up", messages[-1]["content"])

    def test_two_replies_without_tools_in_a_row_mean_it_stopped(self):
        with self.assertRaisesRegex(agent.GaveUp, "really cannot"):
            self.make(Script(said("Hm."), said("I really cannot."))).run()
        script = Script(said("Hm."), call("run_command", command="true"), said("Hm."), said("Done."))
        with self.assertRaisesRegex(agent.GaveUp, "Done"):
            self.make(script).run()
        self.assertEqual(len(script.calls), 4)

    def test_tool_errors_go_back_to_the_model(self):
        script = Script(call("nonsense"), call("run_command", wrong="x"), call("give_up", reason="stop"))
        with self.assertRaises(agent.GaveUp):
            self.make(script).run()
        messages = script.calls[2]["body"]["messages"]
        self.assertIn("no tool", messages[3]["content"])
        self.assertIn("bad arguments", messages[5]["content"])

    def test_web_search_uses_conversations(self):
        search = {"outputs": [
            {"type": "tool.execution", "name": "web_search"},
            {"type": "message.output", "content": [
                {"type": "text", "text": "Published here"},
                {"type": "tool_reference", "tool": "web_search", "title": "Fed", "url": "https://fed.example/h15"}]}]}
        script = Script(call("web_search", query="fed rate"), search, call("give_up", reason="stop"))
        a = self.make(script)
        with self.assertRaises(agent.GaveUp):
            a.run()
        request = script.calls[1]
        self.assertEqual((request["path"], request["body"]["model"], request["body"]["tools"], request["body"]["store"]),
                         ("/conversations", "model-a", [{"type": "web_search"}], False))
        result = json.loads(script.calls[2]["body"]["messages"][-1]["content"])
        self.assertEqual(result, {"answer": "Published here", "sources": [{"title": "Fed", "url": "https://fed.example/h15"}]})
        self.assertEqual(a.log, ["Web search: fed rate"])

    def test_refused_web_search_does_not_end_the_run(self):
        script = Script(call("web_search", query="q"), agent.ApiError(403, "not allowed"), call("give_up", reason="stop"))
        with self.assertRaises(agent.GaveUp):
            self.make(script).run()
        self.assertIn("unavailable", script.calls[2]["body"]["messages"][-1]["content"])

    def test_the_step_limit_is_the_one_configured(self):
        script = Script(*[call("run_command", command="true")] * 3)
        with self.assertRaisesRegex(agent.AgentFailure, "all its 3 steps.*agent_max_steps"):
            self.make(script, max_steps=3).run()
        self.assertEqual(len(script.calls), 3)

    def test_the_default_is_264_steps(self):
        self.assertEqual(self.make(Script()).max_steps, 264)

    def test_no_call_has_a_time_limit(self):
        source = Path(agent.__file__).read_text()
        self.assertNotIn("timeout", source.lower())
        self.assertNotIn("deadline", source.lower())

    def test_reasoning_is_sent_only_when_chosen_and_recorded(self):
        finished = calls(("run_command", dict(command=MAKE)), ("finish", FINISH))
        script = Script(finished)
        a = self.make(script, reasoning="high")
        a.run()
        self.assertEqual(script.calls[0]["body"]["reasoning_effort"], "high")
        self.assertIn("reasoning: high", Path(a.path).with_suffix(".sources.txt").read_text())
        a = self.make(Script(finished))
        a.run()
        self.assertIn("reasoning: model default", Path(a.path).with_suffix(".sources.txt").read_text())

    def test_the_agent_uses_only_the_vendor_interface(self):
        class Other:
            label = "Other"

            def __init__(self):
                self.seen = []

            def complete(self, model, messages, tools, reasoning):
                self.seen.append((model, reasoning))
                return {"text": "", "calls": [
                    {"id": "1", "name": "run_command", "arguments": {"command": MAKE}},
                    {"id": "2", "name": "finish", "arguments": FINISH}]}

        folder, work = self.folder()
        vendor = Other()
        a = agent.Agent("r", vendor, "their-model", PlainBox(work), folder, reasoning="deep", report=lambda text: None)
        a.run()
        self.assertEqual(vendor.seen, [("their-model", "deep")])
        self.assertIn("Other their-model", Path(a.path).with_suffix(".sources.txt").read_text())


class Terminal(unittest.TestCase):
    def test_network_text_cannot_reach_the_terminal_raw(self):
        self.assertEqual(agent.one_line("a\x1b[2Jb\nc\x07"), "a [2Jb c")

    def test_the_prompt(self):
        prompt = agent.system_prompt("2026-01-01")
        self.assertIn("2026-01-01", prompt)
        self.assertIn("untrusted", prompt)
        self.assertNotIn("http", prompt)  # No suggested sources: the model finds its own.
        for word in ("give_up", "run_command", "standard library", "Installing packages is not allowed"):
            self.assertIn(word, prompt)
        self.assertNotIn("--target", prompt)


if __name__ == "__main__":
    unittest.main()
