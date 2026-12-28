"""Exercise the public CLI without a private checkout or a running OpenCode."""
import json
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


def exercise(root, tmp):
    for name in ("bin/opencodeTools", "tools/opencode/opencode-sessions",
                 "tools/opencode/opencode-export-session"):
        target = tmp / "local-ai" / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(root / name, target)
        if not name.endswith("export-session"):
            subprocess.run(["bash", "-n", str(target)], check=True)
    cli = tmp / "opencodeTools"
    cli.symlink_to(tmp / "local-ai/bin/opencodeTools")
    env = dict(HOME=str(tmp), PATH=f"{tmp}:/usr/bin:/bin", TMPDIR=str(tmp), LC_ALL="C.UTF-8")
    calls = tmp / "calls"
    fake = tmp / "opencode"
    fake.write_text("""#!/usr/bin/env python3
import json
from pathlib import Path
import sys

args = sys.argv[1:]
with Path("calls").open("a") as log:
    print(*args, file=log)
if args[:2] == ["session", "list"]:
    rows = json.loads(Path("list.json").read_text())
    if "--max-count" in args:
        rows = rows[:int(args[args.index("--max-count") + 1])]
    print(json.dumps(rows))
elif args[:2] == ["session", "export"]:
    sys.stdout.buffer.write(Path("raw.json").read_bytes())
else:
    sys.exit(9)
""")
    fake.chmod(0o700)
    (tmp / "list.json").write_text('[{"id":"ses_fixture","title":"中文標題","updated":1}]')
    # Deliberately non-canonical bytes to catch reserialization in --no-filter.
    raw = (b'{"info":{"id":"ses_fixture","location":{}, "cost":3},"messages":['
           b'{"type":"assistant","id":"msg_a","sessionID":"ses_fixture","content":['
           b'{"type":"reasoning","text":"","native":{"itemId":"r","reasoningEncryptedContent":"cipher"}},'
           b'{"type":"reasoning","text":"keep","native":{"anthropic":{"signature":"sig"}}}]}]}\n')
    (tmp / "raw.json").write_bytes(raw)
    passed = []

    def run(*args, code=0, call=None):
        calls.write_text("")
        result = subprocess.run([str(cli), *args], cwd=tmp, env=env, capture_output=True,
                                text=True, timeout=20)
        assert result.returncode == code, (args, result.returncode, result.stderr)
        assert calls.read_text().splitlines() == ([] if call is None else [call]), args
        if code:
            assert not result.stdout and result.stderr, args
        passed.append(args)
        return result.stderr if code else result.stdout

    overview = run("help")
    assert "sessions [-n N | --max-count N | --all]" in overview and "預設 32 筆" in overview
    assert "export-session SESSION_ID [--no-filter]" in overview
    assert "help [command [option]]" in overview and "opencodeTools <command> --help" in overview
    assert "[options]" not in overview
    assert run(code=1) == run("--help") == run("-h") == run("help", "help") == overview
    for command, option in (("sessions", "--max-count"), ("export-session", "--no-filter")):
        detail = run("help", command)
        assert detail == run(command, "--help") == run(command, "-h")
        assert f"opencodeTools {command} " in detail and option in detail
        assert "--" + command not in overview + detail
        topic = run("help", command, option)
        assert topic != detail and "選項說明" in detail and "範例" in topic
        assert ("15 位數" if command == "sessions" else "逐位元組") in topic
        if command == "sessions":
            assert all("預設 32 筆" in page and "--all" in page for page in (detail, topic))
        else:
            assert all("簽章" in page and "原生 ID" in page and "敏感資料" in page for page in (detail, topic))
            assert "同一次工具呼叫" in topic and "不保證可以匯入" in topic
            assert "檔案大小" in detail and "不顯示大小摘要" in topic
        for name in (("-n", option) if command == "sessions" else (option,)):
            assert run("help", command, name) == topic
            for flag in ("-h", "--help"):
                assert run(command, name, flag) == run(command, flag, name) == topic
        run(command, "--unknown", "--help", code=2)
        run("help", command, "--unknown", code=2)
        run("--" + command, code=2)
        run("help", "--" + command, code=2)
    all_help = run("help", "sessions", "--all")
    assert "32 筆" in all_help and "不能與" in all_help
    for flag in ("-h", "--help"):
        assert run("sessions", "--all", flag) == run("sessions", flag, "--all") == all_help
    run("help", "unknown", code=2)
    run("help", "export-session", "ses_fixture", code=2)
    run("help", "export-session", "--no-filter", "ses_fixture", code=2)
    run("export-session", "--help", "--max-count", code=2)
    run("sessions", "--help", "--no-filter", code=2)
    run("help", "sessions", "--max-count=3", code=2)
    run("export-session", code=2)
    run("export-session", "not-a-session", code=1)
    run("export-session", "ses_fixture", "--help")
    output = tmp / "ses_fixture.json"
    archive = tmp / "ses_fixture.json.zst"
    assert not output.exists() and not archive.exists()
    for args in (("-n",), ("-n", "0"), ("--max-count=-1",), ("--bad",),
                 ("--all", "-n", "2"), ("--max-count=32", "--all"),
                 ("--all", "--max-count", "1"), ("--all=1",), ("--max-count=",)):
        run("sessions", *args, code=2)

    listing = "session list --global --format json"
    default = listing + " --max-count 32"
    assert "中文標題" in run("sessions", call=default)
    rows = [{"id": f"ses_{i}", "title": f"標題 {i}", "updated": i} for i in range(105, 0, -1)]
    (tmp / "list.json").write_text(json.dumps(rows))

    def ids(output):
        return [line.split()[0] for line in output.splitlines()[2:]]

    expected = [row["id"] for row in rows]
    assert ids(run("sessions", call=default)) == expected[:32]
    for args in (("-n", "3"), ("--max-count", "3"), ("--max-count=3",)):
        assert ids(run("sessions", *args, call=listing + " --max-count 3")) == expected[:3]
    assert ids(run("sessions", "-n", "64", call=listing + " --max-count 64")) == expected[:64]
    assert ids(run("sessions", "--all", call=listing)) == expected
    (tmp / "list.json").write_text("[]")
    assert run("sessions", call=default) == ""

    for flags in ((), ("--no-filter",)):
        report = run("export-session", "ses_fixture", *flags, call="session export ses_fixture")
        data = output.read_bytes()
        if flags:
            assert data == raw and "未過濾" in report
            assert "大小" not in report and report.splitlines()[-1] == "模式: 未過濾的原始 OpenCode JSON"
        else:
            expected = json.loads(raw)
            parts = expected["messages"][0]["content"]
            del parts[0]["native"]["reasoningEncryptedContent"], parts[1]["native"]
            assert data == (json.dumps(expected, ensure_ascii=False, indent=2) + "\n").encode()
            assert "預設過濾" in report
            assert report.splitlines()[-1] == (
                f"大小: 原始 .json {len(raw)} B > 過濾後 .json {len(data)} B > .zst {archive.stat().st_size} B"
            )
        assert subprocess.check_output(["zstd", "-dcq", str(archive)]) == data
        for path in (output, archive):
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
    # Measure UTF-8 bytes, including the final newline, across three size units.
    text = "測試\uff08A\uff0fB\uff09" * 256
    large = raw.replace(b"cipher", b"x" * 2**20).replace(b"keep", text.encode())
    (tmp / "raw.json").write_bytes(large)
    report = run("export-session", "ses_fixture", call="session export ses_fixture")
    assert text in output.read_text()
    assert report.splitlines()[-1] == (
        f"大小: 原始 .json {len(large) / 2**20:.2f} MiB > "
        f"過濾後 .json {output.stat().st_size / 1024:.2f} KiB > .zst {archive.stat().st_size} B"
    )

    # A failed export must not print a success summary.
    archive.unlink()
    archive.mkdir()
    error = run("export-session", "ses_fixture", code=1, call="session export ses_fixture")
    assert "輸出路徑是目錄" in error and "大小:" not in error
    print(f"PUBLIC_CLI_OK cases={len(passed)}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization.")
    with tempfile.TemporaryDirectory(prefix="opencode-cli-") as directory:
        exercise(Path(__file__).resolve().parents[2], Path(directory))
