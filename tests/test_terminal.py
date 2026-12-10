"""Drive the actual executable through a PTY; no terminal emulator package."""
import codecs
import ctypes
import datetime as dt
import errno
import fcntl
import http.server
import json
import math
import os
from pathlib import Path
import pty
import select
import signal
import struct
import subprocess
import tempfile
import termios
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
needs_landlock = unittest.skipUnless(ctypes.CDLL(None).syscall(444, None, ctypes.c_size_t(0), ctypes.c_uint32(1)) > 0,
                                     "this kernel has no Landlock")
ESC = b"\x1b"
UP, DOWN, LEFT, RIGHT = (ESC + value for value in (b"[A", b"[B", b"[D", b"[C"))


class Screen:
    """Interpret the cursor/erase sequences Candles emits, ignoring colors."""
    def __init__(self, rows=36, columns=160):
        self.rows, self.columns = rows, columns
        self.cells = [[" "]*columns for _ in range(rows)]
        self.row = self.column = 0
        self.escape = ""

    def feed(self, text):
        for char in text:
            if self.escape:
                self.escape += char
                if self.escape == "\x1b[":
                    continue
                if self.escape.startswith("\x1b[") and "@" <= char <= "~":
                    params = self.escape[2:-1]
                    if char in "Hf":
                        numbers = params.split(";")
                        self.row = int(numbers[0] or 1)-1
                        self.column = int(numbers[1] or 1)-1 if len(numbers)>1 else 0
                    elif char == "J" and params in ("2", "3"):
                        self.cells = [[" "]*self.columns for _ in range(self.rows)]
                    elif char == "K" and 0 <= self.row < self.rows:
                        start = 0 if params == "2" else self.column
                        self.cells[self.row][start:] = [" "]*(self.columns-start)
                    self.escape = ""
                elif len(self.escape)>64 or not self.escape.startswith("\x1b["):
                    self.escape = ""
            elif char == "\x1b":
                self.escape = char
            elif char == "\r":
                self.column = 0
            elif char == "\n":
                self.row += 1
            elif char >= " ":
                if 0 <= self.row < self.rows and 0 <= self.column < self.columns:
                    self.cells[self.row][self.column] = char
                self.column += 1

    @property
    def text(self):
        return "\n".join("".join(row) for row in self.cells)

    @property
    def header(self):
        return "".join(self.cells[0])


class TerminalTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="candles-pty-")
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)/"home"
        self.folder = Path(self.temporary.name)/"stock data"
        self.folder.mkdir()
        config = self.home/".config/candles"
        config.mkdir(parents=True)
        # The agent must be found beside the program, wherever grabber.py is configured.
        (config/"settings.conf").write_text(f"folder = {self.folder}\nstock = AAA\ngrabber = /no/such/folder/grabber.py\n")
        rows = []
        for i in range(80):
            date = dt.date(2025, 1, 1)+dt.timedelta(days=i)
            close = 100+i*.3+math.sin(i)
            rows.append(f"{date},{close-1},{close},{close+2},{close-2},{1000+i*10}\n")
        for name in ("AAA", "ZZZ"):
            (self.folder/f"{name}.csv").write_text("date,open,close,max,min,volume\n"+"".join(rows))
        (self.folder/"graphs").mkdir()
        points = "".join(f"{i},{1+2*i+.1*math.sin(i)},{1+2*i}\n" for i in range(20))
        (self.folder/"graphs/fixture.graph").write_text(
            "CANDLES_GRAPH 8\ny: AAA | x: ZZZ | test fixture\nZZZ\nAAA\n"
            "1 .99 20 0 0 1 1 0 0\n.05\n3\n0 0 0\n0 0 1\n1\n2\n"+points)
        self.screen = Screen()
        self.master, self.slave = pty.openpty()
        self.original_modes = termios.tcgetattr(self.slave)
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", 36, 160, 0, 0))
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        api_base = self.api_server()
        self.process = subprocess.Popen([str(ROOT/"candles")], stdin=self.slave, stdout=self.slave,
                                        stderr=self.slave, cwd=self.temporary.name,
                                        env={**os.environ, "HOME": str(self.home), "TERM": "xterm-256color", "CANDLES_MISTRAL_API_BASE": api_base},
                                        start_new_session=True)
        self.addCleanup(self.close)
        self.wait(lambda: "AAA" in self.screen.header)

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=3)
        os.close(self.master)
        os.close(self.slave)

    def pump(self, duration=.05):
        end = time.monotonic()+duration
        while time.monotonic()<end:
            readable, _, _ = select.select([self.master], [], [], max(0, end-time.monotonic()))
            if not readable:
                return
            try:
                chunk = os.read(self.master, 65536)
            except OSError as error:
                if error.errno == errno.EIO:
                    return
                raise
            if not chunk:
                return
            self.screen.feed(self.decoder.decode(chunk))

    def wait(self, condition, timeout=4):
        deadline = time.monotonic()+timeout
        while time.monotonic()<deadline:
            self.pump()
            if condition():
                return
            if self.process.poll() is not None:
                break
        self.fail("Terminal condition was not reached:\n"+self.screen.text)

    def send(self, keys):
        if isinstance(keys, str):
            keys = keys.encode()
        os.write(self.master, keys)

    def click(self, column, row, button=0):
        self.send(f"\x1b[<{button};{column};{row}M")

    def quit(self):
        self.send("q")
        self.pump(.1)
        self.assertEqual(self.process.wait(timeout=3), 0)
        self.assertEqual(termios.tcgetattr(self.slave), self.original_modes)

    def open_graph(self):
        self.send("g")
        self.wait(lambda: "Graphs" in self.screen.text)
        self.send(DOWN+b"\r")
        self.wait(lambda: "fixture.graph" in self.screen.text)
        self.send(b"\r")
        self.wait(lambda: "adjusted R2" in self.screen.text)

    def test_stock_mouse_measurement_and_resize(self):
        self.assertFalse(termios.tcgetattr(self.slave)[3] & termios.ICANON)
        self.click(60, 10)
        self.wait(lambda: " O " in self.screen.header and " C " in self.screen.header)
        self.click(60, 10, 2)
        self.wait(lambda: " O " not in self.screen.header)
        self.send("h")
        self.wait(lambda: "measure: click first price" in self.screen.header)
        self.click(60, 10)
        self.wait(lambda: "measure: click second price" in self.screen.header)
        self.send(ESC)
        self.wait(lambda: "measure:" not in self.screen.header)
        self.send("h")
        self.wait(lambda: "measure: click first price" in self.screen.header)
        self.click(60, 10)
        self.wait(lambda: "measure: click second price" in self.screen.header)
        self.click(60, 15)
        self.wait(lambda: "%" in self.screen.header)
        self.send("z")
        self.wait(lambda: "%" not in self.screen.header)
        self.screen = Screen(40, 180)
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 180, 0, 0))
        os.kill(self.process.pid, signal.SIGWINCH)
        self.wait(lambda: "AAA" in self.screen.header and "quit" in self.screen.text)
        self.quit()

    def test_search_and_wrapping_strategy_menu(self):
        self.send("s")
        self.wait(lambda: "ZZZ" in self.screen.text)
        self.send("ZZ")
        self.pump(.1)
        self.send(b"\r")
        self.wait(lambda: "ZZZ" in self.screen.header)
        self.assertIn("stock = ZZZ", (self.home/".config/candles/settings.conf").read_text())
        self.send("j")
        self.wait(lambda: "Strategy shown on click" in self.screen.text)
        self.send(UP+b"\r")  # First entry wraps to the final strategy.
        self.wait(lambda: "Strategy shown on click" not in self.screen.text)
        self.assertIn("click_strategy = bb_strat", (self.home/".config/candles/strategy.conf").read_text())
        self.quit()

    def test_candidate_cancel_reopen_and_generate(self):
        # Current version-15 form: y=AAA, x=Time, maximum degree 3,
        # exhaustive selection, levels, all dates, no significance trimming.
        fields = [15, 0, "AAA", "-", "-", 1, "-", "-", "-", 0, 0, 1, 0,
                  1, 1, 1, 0, 0, 3, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0, 0,
                  0, 0, 0, 0, 0, 0]
        self.assertEqual(len(fields), 36)
        (self.home/".config/candles/graphs.conf").write_text(
            "form = "+"|".join(map(str, fields))+"\nstandardize = 1\n")
        for cancel in (True, True, False):
            self.send("g")
            self.wait(lambda: "Graphs" in self.screen.text)
            self.send(b"\r")
            self.wait(lambda: "Maximum polynomial degree: 3" in self.screen.text)
            self.send(b"\r")
            self.wait(lambda: "Select model" in self.screen.text)
            self.send(ESC if cancel else b"\r")
            if not cancel:
                self.wait(lambda: "adjusted R2" in self.screen.text)
                self.send(ESC)
            self.wait(lambda: "Select model" not in self.screen.text and
                      "adjusted R2" not in self.screen.text and "AAA" in self.screen.header)
        self.quit()

    def test_saved_regression_panels_diagnostics_and_filename_editing(self):
        self.open_graph()
        self.send("p")
        self.wait(lambda: "Coefficient tests" in self.screen.text)
        before = self.screen.text
        self.send(RIGHT)
        self.wait(lambda: self.screen.text != before)
        self.assertIn("Coefficient tests", self.screen.text)
        self.send("i")
        self.wait(lambda: "Graph creation settings" in self.screen.text)
        self.assertNotIn("Coefficient tests", self.screen.text)
        self.send("i")
        self.wait(lambda: "Graph creation settings" not in self.screen.text)
        self.send("h")
        self.wait(lambda: "Residuals" in self.screen.text and "focus: residues" in self.screen.text)
        self.send("j")
        self.wait(lambda: "focus: histogram" in self.screen.text)
        self.send("t")
        self.wait(lambda: "x: ZZZ" in self.screen.text)
        self.send(ESC)
        self.wait(lambda: "adjusted R2" in self.screen.text)
        self.send("b")
        self.wait(lambda: "Confidence level" in self.screen.text)
        self.send(b"\r")
        self.wait(lambda: "Confidence level" not in self.screen.text)
        self.send("b")
        self.pump(.1)
        self.send("e")
        self.wait(lambda: "X value" in self.screen.text)
        self.send(b"\r")
        self.wait(lambda: "nearby observations" in self.screen.text)
        self.send("p")
        self.wait(lambda: "Prediction interval level" in self.screen.text)
        self.send(b"\r")
        self.wait(lambda: "95% prediction" in self.screen.text and "interval: [" in self.screen.text)
        self.send(ESC)
        self.wait(lambda: "adjusted R2" in self.screen.text)
        self.send("s")
        self.wait(lambda: "Save graph as:" in self.screen.text)
        self.send(LEFT*6+b"_edited\r")
        self.wait(lambda: "Saved graph:" in self.screen.text)
        self.assertTrue((self.folder/"graphs/fixture_01_edited.graph").is_file())
        self.send(ESC)
        self.wait(lambda: "AAA" in self.screen.header and "adjusted R2" not in self.screen.text)
        self.quit()

    def api_server(self):
        """A local stand-in for the Mistral API; the real helper talks to it."""
        self.api = api = {"answer": {}, "delay": 0.0, "requests": [], "models": {}, "reasoning": []}

        class Handler(http.server.BaseHTTPRequestHandler):
            def reply(handler, data):
                reply = json.dumps(data).encode()
                try:
                    handler.send_response(200)
                    handler.send_header("Content-Length", str(len(reply)))
                    handler.end_headers()
                    handler.wfile.write(reply)
                except BrokenPipeError:
                    pass                    # The client cancelled.

            def do_POST(handler):
                body = json.loads(handler.rfile.read(int(handler.headers["Content-Length"])))
                api["requests"].append((handler.path, handler.headers["Authorization"], body))
                time.sleep(api["delay"])
                handler.reply(api["answer"])

            def do_GET(handler):
                key = handler.headers["Authorization"]
                api["requests"].append((handler.path, key, None))
                names = api["models"].get(key, [])
                handler.reply({"data": [{"id": name, "capabilities": {"completion_chat": True, "function_calling": True,
                                                                      "reasoning": name in api["reasoning"]}}
                                        for name in names] +
                                       [{"id": "no-tools", "capabilities": {"completion_chat": True}}]})

            def log_message(handler, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_port}/v1"

    def save_answer(self, name, description="A made up series, for testing."):
        command = "printf 'date,value\\n2025-01-03,2.5\\n2025-01-02,1\\n' > made.csv"
        return {"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "run_command", "arguments": json.dumps({"command": command})}},
            {"id": "c2", "type": "function", "function": {"name": "finish", "arguments": json.dumps({
                "file": "made.csv", "name": name, "description": description})}}]}}]}

    def save_dataset(self):
        self.wait(lambda: "Dataset ready" in self.screen.text, timeout=15)
        self.send(b"\r")
        self.wait(lambda: "Saved dataset" in self.screen.text)

    def registered_key(self, model="model-a"):
        (self.home/".config/candles/agent_keys.conf").write_text(f"active\t1\nkey\t1\tmistral\twork\t{model}\tkey-one\n")

    def ask_agent(self, text):
        self.send("d")
        self.wait(lambda: "Agent key" in self.screen.text)
        self.send(DOWN+DOWN+b"\r")
        self.wait(lambda: "Describe the dataset" in self.screen.text)
        self.send(text)
        self.pump(.1)
        self.send(b"\r")

    def open_keys(self):
        self.send("d")
        self.wait(lambda: "Agent key" in self.screen.text)
        self.send(DOWN+DOWN+DOWN+b"\r")

    def enter_new_key(self, name, secret):
        self.wait(lambda: "Name for this key" in self.screen.text)
        self.send(name)
        self.pump(.1)
        self.send(b"\r")
        self.wait(lambda: "API key:" in self.screen.text)
        self.send(secret)
        self.pump(.1)
        self.assertNotIn(secret, self.screen.text)
        self.assertIn("*" * len(secret), self.screen.text)
        self.send(b"\r")

    @needs_landlock
    def test_keys_are_named_active_key_and_each_model_are_remembered(self):
        self.api["models"] = {"Bearer key-one": ["model-a", "model-b"], "Bearer key-two": ["model-c"]}
        self.api["answer"] = self.save_answer("demo series")
        # The first request has no key: it asks for one, then for its model.
        self.send("d")
        self.wait(lambda: "Agent key: none" in self.screen.text and "Agent model: none" in self.screen.text)
        self.send(DOWN+DOWN+b"\r")
        self.enter_new_key("work", "key-one")
        self.wait(lambda: "model-b" in self.screen.text, timeout=10)
        self.assertNotIn("no-tools", self.screen.text)
        self.send(DOWN+b"\r")  # model-b
        self.wait(lambda: "Describe the dataset" in self.screen.text)
        self.send("two points")
        self.pump(.1)
        self.send(b"\r")
        self.save_dataset()
        self.assertIn("Saved dataset demo_series: 2 rows", self.screen.text)
        self.assertEqual(self.api["requests"][-1][1], "Bearer key-one")
        self.assertEqual(self.api["requests"][-1][2]["model"], "model-b")
        self.assertEqual((self.folder/"data/demo_series.csv").read_text(),
                         "date,value\n2025-01-02,1\n2025-01-03,2.5\n")
        sources = (self.folder/"data/demo_series.sources.txt").read_text()
        self.assertIn("two points", sources)
        self.assertIn("Command: printf", sources)
        self.assertIn("model-b (key: work, reasoning: model default)", sources)
        self.assertNotIn("key-one", sources)
        path = self.home/".config/candles/agent_keys.conf"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

        # A second key becomes active, with its own model.
        self.open_keys()
        self.wait(lambda: "Agent keys" in self.screen.text and "* work (Mistral)" in self.screen.text)
        self.send(DOWN+b"\r")  # Add a key
        self.enter_new_key("home", "key-two")
        self.wait(lambda: "model-c" in self.screen.text, timeout=10)
        self.send(b"\r")
        self.wait(lambda: "home now uses model-c" in self.screen.text)

        # Going back to the first key brings back its model, and all of it is in the file.
        self.open_keys()
        self.wait(lambda: "* home (Mistral)" in self.screen.text)
        self.send(UP+b"\r")  # From home up to work.
        self.wait(lambda: "Using the key work, model model-b" in self.screen.text)
        self.send("d")
        self.wait(lambda: "Agent key: work" in self.screen.text and "Agent model: model-b" in self.screen.text)
        self.send(b"\x1b")
        self.wait(lambda: "Agent key" not in self.screen.text)
        self.quit()
        conf = path.read_text()
        self.assertIn("active\t1\n", conf)
        self.assertIn("key\t1\tmistral\twork\tmodel-b\tkey-one\n", conf)
        self.assertIn("key\t2\tmistral\thome\tmodel-c\tkey-two\n", conf)

    def test_the_model_list_is_fetched_each_time_and_the_choice_is_marked(self):
        self.registered_key("model-b")
        self.api["models"] = {"Bearer key-one": ["model-a", "model-b", "model-new"]}
        self.send("d")
        self.wait(lambda: "Agent model: model-b" in self.screen.text)
        self.send(DOWN*4+b"\r")
        self.wait(lambda: "model-new" in self.screen.text, timeout=10)
        self.send("MODEL-N")
        self.pump(.1)
        self.send(b"\r")
        self.wait(lambda: "work now uses model-new" in self.screen.text)
        self.assertEqual(self.api["requests"][-1][:2], ("/v1/models", "Bearer key-one"))
        self.quit()

    def test_removing_a_key_asks_first_and_forgets_it(self):
        self.registered_key()
        self.open_keys()
        self.wait(lambda: "Remove a key" in self.screen.text)
        self.send(UP+b"\r")  # work is first, so up wraps to Remove a key.
        self.wait(lambda: "Remove which key?" in self.screen.text)
        self.send(b"\r")
        self.wait(lambda: "Remove work" in self.screen.text)
        self.send(b"\r")  # Keep it is the default.
        self.wait(lambda: "Are you sure" not in self.screen.text)
        self.assertIn("key-one", (self.home/".config/candles/agent_keys.conf").read_text())
        self.open_keys()
        self.wait(lambda: "Remove a key" in self.screen.text)
        self.send(UP+b"\r")
        self.wait(lambda: "Remove which key?" in self.screen.text)
        self.send(b"\r")
        self.wait(lambda: "Remove work" in self.screen.text)
        self.send(DOWN+b"\r")
        self.wait(lambda: "Removed the key work" in self.screen.text)
        self.assertNotIn("key-one", (self.home/".config/candles/agent_keys.conf").read_text())
        self.quit()

    def choose_reasoning(self, level):
        self.send("d")
        self.wait(lambda: "Agent reasoning" in self.screen.text)
        self.send(UP+b"\r")  # Wraps to the last entry.
        self.wait(lambda: "xhigh" in self.screen.text, timeout=10)
        self.send(level)
        self.pump(.1)
        self.send(b"\r")

    def choose_model(self, name):
        self.send("d")
        self.wait(lambda: "Agent model" in self.screen.text)
        self.send(DOWN*4+b"\r")
        self.wait(lambda: name in self.screen.text and "Agent model" in self.screen.text, timeout=10)
        self.send(name)
        self.pump(.1)
        self.send(b"\r")
        self.wait(lambda: f"now uses {name}" in self.screen.text)

    @needs_landlock
    def test_reasoning_is_remembered_per_key_and_model_and_sent(self):
        self.registered_key("model-a")
        self.api["models"] = {"Bearer key-one": ["model-a", "model-b"]}
        self.api["reasoning"] = ["model-a", "model-b"]
        self.api["answer"] = self.save_answer("thought")
        self.choose_reasoning("high")
        self.wait(lambda: "work with model-a: reasoning high" in self.screen.text)
        self.ask_agent("one series")
        self.save_dataset()
        self.assertEqual(self.api["requests"][-1][2]["reasoning_effort"], "high")
        self.assertIn("reasoning: high", (self.folder/"data/thought.sources.txt").read_text())

        # Another model of the key starts from its default, and has its own level.
        self.choose_model("model-b")
        self.send("d")
        self.wait(lambda: "Agent reasoning: Model default" in self.screen.text)
        self.send(b"\x1b")
        self.wait(lambda: "Agent reasoning" not in self.screen.text)
        self.ask_agent("another")
        self.save_dataset()
        self.assertIn("thought_02", self.screen.text)
        self.assertNotIn("reasoning_effort", self.api["requests"][-1][2])

        # Going back to the first model brings its level back.
        self.choose_model("model-a")
        self.send("d")
        self.wait(lambda: "Agent reasoning: high" in self.screen.text)
        self.send(b"\x1b")
        self.wait(lambda: "Agent reasoning" not in self.screen.text)
        self.assertIn("reasoning\t1\tmodel-a\thigh\n", (self.home/".config/candles/agent_keys.conf").read_text())

        # Model default forgets it.
        self.choose_reasoning("MODEL")
        self.wait(lambda: "reasoning Model default" in self.screen.text)
        self.assertNotIn("reasoning\t", (self.home/".config/candles/agent_keys.conf").read_text())
        self.quit()

    def test_a_model_without_reasoning_says_so(self):
        self.registered_key("model-a")
        self.api["models"] = {"Bearer key-one": ["model-a"]}
        self.send("d")
        self.wait(lambda: "Agent reasoning" in self.screen.text)
        self.send(UP+b"\r")
        self.wait(lambda: "does not list reasoning levels for model-a" in self.screen.text, timeout=10)
        self.quit()

    @needs_landlock
    def test_the_description_is_in_the_middle_and_the_user_names_the_file(self):
        self.registered_key()
        text = "A made up series with a long enough description to need wrapping inside of the box on the screen, for testing only."
        self.api["answer"] = self.save_answer("suggested_name", text)
        self.ask_agent("something")
        self.wait(lambda: "Dataset ready" in self.screen.text, timeout=15)
        lines = self.screen.text.split("\n")
        row = next(i for i, line in enumerate(lines) if "A made up series" in line)
        self.assertTrue(len(lines) // 4 < row < 3 * len(lines) // 4, row)
        self.assertIn("for testing only.", self.screen.text)
        self.assertIn("Save as: suggested_name", self.screen.text)
        self.assertIn("2 rows, 2025-01-02 to 2025-01-03", self.screen.text)
        self.send(b"\x7f"*len("suggested_name")+b"my rates")
        self.pump(.1)
        self.send(b"\r")
        self.wait(lambda: "Saved dataset my_rates: 2 rows" in self.screen.text)
        self.assertIn("2025-01-03,2.5", (self.folder/"data/my_rates.csv").read_text())
        self.assertIn("something", (self.folder/"data/my_rates.sources.txt").read_text())
        self.quit()

    @needs_landlock
    def test_discarding_asks_first(self):
        self.registered_key()
        self.api["answer"] = self.save_answer("unwanted")
        self.ask_agent("something")
        self.wait(lambda: "Dataset ready" in self.screen.text, timeout=15)
        self.send(b"\x1b")
        self.wait(lambda: "Discard this dataset?" in self.screen.text)
        self.send(b"\r")  # Keep it is the default.
        self.wait(lambda: "Save as: unwanted" in self.screen.text)
        self.send(b"\x1b")
        self.wait(lambda: "Discard this dataset?" in self.screen.text)
        self.send(DOWN+b"\r")
        self.wait(lambda: "Dataset discarded" in self.screen.text)
        self.assertFalse((self.folder/"data").exists())
        self.quit()

    @needs_landlock
    def test_the_agent_giving_up_is_shown_in_the_middle(self):
        self.registered_key()
        self.api["answer"] = {"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "give_up", "arguments": json.dumps({
                "reason": "Nobody publishes this series."})}}]}}]}
        self.ask_agent("something impossible")
        self.wait(lambda: "The agent gave up" in self.screen.text, timeout=15)
        self.assertIn("Nobody publishes this series.", self.screen.text)
        self.send(b"x")
        self.wait(lambda: "The agent gave up" not in self.screen.text)
        self.assertFalse((self.folder/"data").exists())
        self.quit()

    @needs_landlock
    def test_ctrl_c_cancels_the_agent_not_the_program(self):
        self.registered_key()
        self.api.update(delay=30, answer={})
        self.ask_agent("slow one")
        self.wait(lambda: "Ctrl+C cancels" in self.screen.text, timeout=10)
        self.send(b"\x03")
        self.wait(lambda: "Agent cancelled" in self.screen.text)
        self.assertIsNone(self.process.poll())
        self.assertFalse((self.folder/"data").exists())
        self.quit()

    @needs_landlock
    def test_agent_cancel_and_failure_leave_no_data(self):
        self.registered_key()
        self.api.update(delay=1, answer={"choices": [{"message": {"role": "assistant", "content": "No such data \x1b[31mexists"}}]})
        self.ask_agent("first")
        self.wait(lambda: "Ctrl+C cancels" in self.screen.text, timeout=10)
        self.send(b"\x1b")
        self.wait(lambda: "Agent cancelled" in self.screen.text)
        self.ask_agent("second")
        self.wait(lambda: "No such data" in self.screen.text, timeout=20)  # After being asked to carry on.
        self.assertIn("The agent gave up", self.screen.text)
        self.send(b"x")
        self.wait(lambda: "The agent gave up" not in self.screen.text)
        self.assertFalse((self.folder/"data").exists())
        self.quit()

    def test_a_broken_key_file_is_reported_and_kept(self):
        path = self.home/".config/candles/agent_keys.conf"
        path.write_text("key\tbroken\n")
        self.open_keys()
        self.wait(lambda: "invalid line 1" in self.screen.text)
        self.assertEqual(path.read_text(), "key\tbroken\n")
        self.quit()
