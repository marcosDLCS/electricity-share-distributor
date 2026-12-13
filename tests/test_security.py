"""Unit tests for the security and privacy validation harness."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import openpyxl
import pytest

from src.security import (
    SECRET_PATTERN_RULES,
    _describe_violation_category,
    check_privacy,
    clear_private_signatures_cache,
    find_coordinate_leaks,
    find_cups_leaks,
    find_path_leaks,
    find_secret_leaks,
    get_known_private_coordinates,
    get_known_private_signatures,
    is_synthetic_coordinate_pair,
    is_synthetic_cups,
    main,
    scan_directory,
    scan_file,
    scan_git_history,
    scan_git_staged,
    scan_xlsx_file,
)

# Test fixture string constructed dynamically so it does not contain any real CUPS
PROHIBITED_SAMPLE_CUPS = "ES" + "9" * 16 + "ZZ"
PROHIBITED_SAMPLE_CUPS_2 = "ES" + "8" * 16 + "WW"


def test_is_synthetic_cups_valid() -> None:
    assert is_synthetic_cups("ES0021000000000001AA")
    assert is_synthetic_cups("ES0021000000000002BB")
    assert is_synthetic_cups("ES0021000000000009II")
    assert is_synthetic_cups("es0021000000000001aa")


def test_is_synthetic_cups_real_detected() -> None:
    # Non-synthetic CUPS format must return False
    assert not is_synthetic_cups(PROHIBITED_SAMPLE_CUPS)
    assert not is_synthetic_cups("ES" + "1234567890123456" + "AB")


def test_find_cups_leaks_clean() -> None:
    clean_text = "Participant 1: ES0021000000000001AA, Participant 2: ES0021000000000002BB"
    assert find_cups_leaks(clean_text) == []


def test_find_cups_leaks_dirty() -> None:
    dirty_text = f"Prohibited CUPS in text: {PROHIBITED_SAMPLE_CUPS} and ES0021000000000001AA"
    leaks = find_cups_leaks(dirty_text)
    assert leaks == [PROHIBITED_SAMPLE_CUPS]


def test_find_path_leaks() -> None:
    clean_text = "Relative link: [file](../src/cli.py) or `src/cli.py`"
    assert find_path_leaks(clean_text) == []

    # Prohibited local file paths
    fake_path = "/Users" + "/john/workspace/project"
    dirty_text = f"Local file: {fake_path} and file:///Users/someone/doc.md"
    leaks = find_path_leaks(dirty_text)
    assert len(leaks) >= 1


def test_scan_file(tmp_path: Path) -> None:
    file_clean = tmp_path / "clean.md"
    file_clean.write_text("All good with ES0021000000000001AA\n")
    assert scan_file(file_clean) == []

    file_dirty = tmp_path / "dirty.md"
    file_dirty.write_text(f"Header\nLeak: {PROHIBITED_SAMPLE_CUPS}\nFooter\n")
    findings = scan_file(file_dirty)
    assert len(findings) == 1
    assert findings[0][0] == 2  # Line 2
    assert findings[0][1] == PROHIBITED_SAMPLE_CUPS


def test_get_known_private_signatures_from_cups_json(tmp_path: Path) -> None:
    """Verify that get_known_private_signatures extracts non-synthetic CUPS from cups.json."""
    cups_dir = tmp_path / ".input" / "cups"
    cups_dir.mkdir(parents=True, exist_ok=True)
    cups_file = cups_dir / "cups.json"

    data = [
        {"cups": "ES0021000000000001AA", "use": "piscina", "primary": False},
        {"cups": PROHIBITED_SAMPLE_CUPS_2, "use": "aerotermia", "primary": True},
    ]
    cups_file.write_text(json.dumps(data), encoding="utf-8")

    sigs = get_known_private_signatures(tmp_path)
    assert PROHIBITED_SAMPLE_CUPS_2 in sigs
    assert PROHIBITED_SAMPLE_CUPS_2[8:] in sigs
    assert "ES0021000000000001AA" not in sigs


def test_get_known_private_signatures_from_flat_cups_json(tmp_path: Path) -> None:
    """Verify discovery from fallback .input/cups.json location."""
    input_dir = tmp_path / ".input"
    input_dir.mkdir(parents=True, exist_ok=True)
    cups_file = input_dir / "cups.json"

    data = {"primary_point": PROHIBITED_SAMPLE_CUPS_2}
    cups_file.write_text(json.dumps(data), encoding="utf-8")

    sigs = get_known_private_signatures(tmp_path)
    assert PROHIBITED_SAMPLE_CUPS_2 in sigs
    assert PROHIBITED_SAMPLE_CUPS_2[8:] in sigs


def test_clear_private_signatures_cache() -> None:
    """Verify cache clearing function resets the global cache."""
    clear_private_signatures_cache()
    # Cache is cleared, next call recalculates
    sigs = get_known_private_signatures()
    assert isinstance(sigs, set)


def test_scan_xlsx_file_clean(tmp_path: Path) -> None:
    """Verify scan_xlsx_file returns no findings for clean workbook with synthetic CUPS."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "Header"
    ws["B1"] = "ES0021000000000001AA"
    ws["C1"] = 45.67

    xlsx_file = tmp_path / "clean.xlsx"
    wb.save(xlsx_file)
    wb.close()

    assert scan_xlsx_file(xlsx_file) == []
    assert scan_file(xlsx_file) == []


def test_scan_xlsx_file_dirty(tmp_path: Path) -> None:
    """Verify scan_xlsx_file flags prohibited non-synthetic CUPS in cells."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "PlantData"
    ws["B3"] = f"Facility {PROHIBITED_SAMPLE_CUPS} load"

    xlsx_file = tmp_path / "dirty.xlsx"
    wb.save(xlsx_file)
    wb.close()

    findings = scan_xlsx_file(xlsx_file)
    assert len(findings) == 1
    assert findings[0][0] == 3  # Row 3
    assert findings[0][1] == PROHIBITED_SAMPLE_CUPS
    assert "[PlantData] Row 3:" in findings[0][2]

    # scan_file must also delegate to scan_xlsx_file
    delegated = scan_file(xlsx_file)
    assert len(delegated) == 1
    assert delegated[0][1] == PROHIBITED_SAMPLE_CUPS


def test_scan_xlsx_file_path_leak(tmp_path: Path) -> None:
    """Verify scan_xlsx_file detects local filesystem paths in cell values."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Paths"
    fake_path = "/Users" + "/developer/code/esd"
    ws["A1"] = fake_path

    xlsx_file = tmp_path / "paths.xlsx"
    wb.save(xlsx_file)
    wb.close()

    findings = scan_xlsx_file(xlsx_file)
    assert len(findings) >= 1
    assert fake_path in findings[0][1]


def test_scan_xlsx_file_invalid_or_missing(tmp_path: Path) -> None:
    """Verify scan_xlsx_file gracefully returns empty list for non-existent or corrupt files."""
    missing = tmp_path / "non_existent.xlsx"
    assert scan_xlsx_file(missing) == []

    corrupt = tmp_path / "corrupt.xlsx"
    corrupt.write_text("not a valid zip", encoding="utf-8")
    assert scan_xlsx_file(corrupt) == []


def test_scan_directory_detects_xlsx_outside_ignored_dirs(tmp_path: Path) -> None:
    """Verify scan_directory inspects .xlsx files outside ignored dirs and ignores .input/.curated."""
    # 1. Dirty .xlsx in a tracked directory
    tracked_dir = tmp_path / "docs"
    tracked_dir.mkdir(parents=True, exist_ok=True)
    tracked_wb = openpyxl.Workbook()
    tracked_wb.active["A1"] = PROHIBITED_SAMPLE_CUPS
    tracked_file = tracked_dir / "example.xlsx"
    tracked_wb.save(tracked_file)
    tracked_wb.close()

    # 2. Dirty .xlsx inside .input/ (ignored)
    input_dir = tmp_path / ".input" / "generation"
    input_dir.mkdir(parents=True, exist_ok=True)
    input_wb = openpyxl.Workbook()
    input_wb.active["A1"] = PROHIBITED_SAMPLE_CUPS
    input_file = input_dir / "gen.xlsx"
    input_wb.save(input_file)
    input_wb.close()

    # 3. Dirty .xlsx inside .curated/ (ignored)
    curated_dir = tmp_path / ".curated"
    curated_dir.mkdir(parents=True, exist_ok=True)
    curated_wb = openpyxl.Workbook()
    curated_wb.active["A1"] = PROHIBITED_SAMPLE_CUPS
    curated_file = curated_dir / "curated.xlsx"
    curated_wb.save(curated_file)
    curated_wb.close()

    findings = scan_directory(tmp_path)
    assert tracked_file in findings
    assert findings[tracked_file][0][1] == PROHIBITED_SAMPLE_CUPS
    assert input_file not in findings
    assert curated_file not in findings


def test_scan_git_staged_detects_staged_xlsx(tmp_path: Path) -> None:
    """Verify scan_git_staged inspects staged .xlsx files in the git index."""
    repo = tmp_path / "test_repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)

    # 1. Create and stage a dirty .xlsx
    dirty_wb = openpyxl.Workbook()
    dirty_wb.active["B2"] = PROHIBITED_SAMPLE_CUPS
    dirty_file = repo / "staged_dirty.xlsx"
    dirty_wb.save(dirty_file)
    dirty_wb.close()

    subprocess.run(["git", "add", "staged_dirty.xlsx"], cwd=repo, check=True)

    findings = scan_git_staged(repo)
    assert "staged_dirty.xlsx" in findings
    assert findings["staged_dirty.xlsx"][0][0] == 2  # Row 2
    assert findings["staged_dirty.xlsx"][0][1] == PROHIBITED_SAMPLE_CUPS

    # 2. Stage a file in .input/ (ignored)
    input_dir = repo / ".input"
    input_dir.mkdir()
    input_wb = openpyxl.Workbook()
    input_wb.active["A1"] = PROHIBITED_SAMPLE_CUPS
    input_file = input_dir / "input_dirty.xlsx"
    input_wb.save(input_file)
    input_wb.close()

    subprocess.run(["git", "add", "-f", ".input/input_dirty.xlsx"], cwd=repo, check=True)
    findings2 = scan_git_staged(repo)
    assert ".input/input_dirty.xlsx" not in findings2


def test_entire_repository_is_clean() -> None:
    """Ensure the current workspace repository is 100% free of real CUPS identifiers."""
    repo_root = Path.cwd()
    findings = scan_directory(repo_root)
    assert findings == {}, f"Prohibited CUPS found in files: {findings}"


def test_entire_git_history_is_clean() -> None:
    """Ensure all commits in git history are completely free of real CUPS identifiers."""
    history_findings = scan_git_history(Path.cwd())
    assert history_findings == [], f"Prohibited CUPS found in git history: {history_findings}"


def test_check_privacy_succeeds() -> None:
    """Ensure the check_privacy entry point returns 0 for a clean repository."""
    assert check_privacy(include_history=True) == 0
    assert check_privacy(staged_only=True) == 0


def test_scan_git_history_detects_commit_message_and_diff_leaks(tmp_path: Path) -> None:
    """Verify streamed scan_git_history detects message/diff leaks and exempts security files."""
    # Non-git directory returns empty cleanly
    non_repo = tmp_path / "not_a_repo"
    non_repo.mkdir()
    assert scan_git_history(non_repo) == []

    repo = tmp_path / "history_repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)

    # 1. Clean commit with synthetic CUPS
    clean_file = repo / "clean.txt"
    clean_file.write_text("Synthetic: ES0021000000000001AA\n", encoding="utf-8")
    subprocess.run(["git", "add", "clean.txt"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "chore: add synthetic fixture"], cwd=repo, check=True)
    assert scan_git_history(repo) == []

    # 2. Commit adding a file with real CUPS and local path leak
    dirty_file = repo / "notes.md"
    fake_path = "/Users" + "/alice/project"
    dirty_file.write_text(
        f"Real CUPS: {PROHIBITED_SAMPLE_CUPS}\nPath: {fake_path}\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "notes.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "docs: add sample notes"], cwd=repo, check=True)

    # 3. Commit with prohibited CUPS in commit message
    clean_file.write_text("Synthetic: ES0021000000000002BB\n", encoding="utf-8")
    subprocess.run(["git", "add", "clean.txt"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-m", f"fix: trace {PROHIBITED_SAMPLE_CUPS_2}"],
        cwd=repo,
        check=True,
    )

    # 4. Commit modifying security.py with path pattern (path leaks exempted for security.py)
    sec_dir = repo / "src"
    sec_dir.mkdir()
    (sec_dir / "security.py").write_text(
        f'PATH_EXAMPLE = "{fake_path}"\n',
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "src/security.py"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "chore: update security regex"], cwd=repo, check=True)

    findings = scan_git_history(repo)
    leaks_by_location = {(loc, leak): commit_hash for commit_hash, loc, leak in findings}

    assert all(len(commit_hash) == 8 for commit_hash, _, _ in findings)
    assert ("notes.md", PROHIBITED_SAMPLE_CUPS) in leaks_by_location
    assert ("commit-message", PROHIBITED_SAMPLE_CUPS_2) in leaks_by_location
    assert ("notes.md", fake_path) in leaks_by_location
    assert all(PROHIBITED_SAMPLE_CUPS not in loc and fake_path not in loc for _, loc, _ in findings)
    # Only one path leak (from notes.md), NOT a second one from src/security.py
    path_findings = [item for item in findings if item[2] == fake_path]
    assert len(path_findings) == 1


def test_find_secret_leaks_detects_all_patterns() -> None:
    """Verify find_secret_leaks detects PEM keys, Bearer tokens, API keys, AWS, GitHub, and Slack tokens."""
    assert find_secret_leaks("Standard configuration without credentials or secrets.") == []

    # Dynamic constructions so this test file contains zero literal secret patterns
    priv_key = "-----BEGIN " + "RSA PRIVATE KEY-----"
    bearer = "Bearer " + "x" * 24
    api_assign = "api_key" + " = 'secret_" + "token_123456'"
    aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    gh_token = "ghp_" + "a" * 36
    slack_token = "xoxb-" + "1234567890abcdef"

    for sample in (priv_key, bearer, api_assign, aws_key, gh_token, slack_token):
        leaks = find_secret_leaks(f"config: {sample}")
        assert len(leaks) == 1
        assert leaks[0].startswith("Secret pattern: ")


def test_coordinate_allowlist_and_leak_detection() -> None:
    """Verify synthetic city-center coordinates pass while arbitrary/non-synthetic coordinates fail."""
    assert is_synthetic_coordinate_pair(40.4168, -3.7038)
    assert is_synthetic_coordinate_pair(39.46991234, -0.37631234)
    assert not is_synthetic_coordinate_pair(float("42." + "1234"), float("-3." + "5678"))

    # Approved city centers & cardinals must produce zero leaks
    clean_text = (
        "Madrid (40.4168, -3.7038), Valencia (39.46991234, -0.37631234), "
        "40.4168°N, 3.7038°W, and fractional weights [0.7142, 0.1429, 0.0715] "
        "or array [33.33333, 16.66666, 16.66666]."
    )
    assert find_coordinate_leaks(clean_text, private_coordinates=set()) == []

    # Non-synthetic coordinate pair & cardinal degree strings must be flagged
    non_synth_pair = "42." + "1234, -3." + "5678"
    assert find_coordinate_leaks(f"Location: {non_synth_pair}", private_coordinates=set()) == [
        f"Coordinate pair: {non_synth_pair}"
    ]

    non_synth_cardinal = "42." + "1234° N"
    assert find_coordinate_leaks(f"Site: {non_synth_cardinal}", private_coordinates=set()) == [
        f"Geographic coordinate: {non_synth_cardinal}"
    ]


def test_known_private_coordinates_discovery_and_enforcement(tmp_path: Path) -> None:
    """Verify private coordinates from cups.json/.esd_config.json are discovered and blocked."""
    cups_dir = tmp_path / ".input" / "cups"
    cups_dir.mkdir(parents=True)
    lat_priv = "42." + "987654"
    lon_priv = "-2." + "654321"
    (cups_dir / "cups.json").write_text(
        json.dumps(
            [
                {"cups": "ES0021000000000001AA", "lat": float(lat_priv), "long": float(lon_priv)},
                {"cups": "ES0021000000000002BB", "lat": 40.4168, "long": -3.7038},
            ]
        ),
        encoding="utf-8",
    )
    lat_cfg = "43." + "1112"
    lon_cfg = "-5." + "4443"
    (tmp_path / ".esd_config.json").write_text(
        json.dumps({"latitude": float(lat_cfg), "longitude": float(lon_cfg)}),
        encoding="utf-8",
    )

    clear_private_signatures_cache()
    sigs = get_known_private_coordinates(tmp_path)
    assert ("42." + "9877") in sigs
    assert ("42." + "9876") in sigs
    assert ("-2." + "6543") in sigs
    assert ("43." + "1112") in sigs
    assert ("-5." + "4443") in sigs
    assert "40.4168" not in sigs

    dirty_file = tmp_path / "notes.md"
    dirty_file.write_text(f"Weather file 2024_{'42.' + '9877'}.csv\n", encoding="utf-8")
    dir_findings = scan_directory(tmp_path)
    assert dirty_file in dir_findings
    assert any("Private coordinate" in leak for _, leak, _ in dir_findings[dirty_file])


def test_secret_leaks_across_file_xlsx_staged_and_history(tmp_path: Path) -> None:
    """Verify secrets are flagged across text files, .xlsx workbooks, staged diffs, and git history."""
    aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    gh_token = "ghp_" + "b" * 36

    # 1. Text file & .xlsx file
    txt_file = tmp_path / "creds.txt"
    txt_file.write_text(f"token={aws_key}\n", encoding="utf-8")
    txt_findings = scan_file(txt_file)
    assert len(txt_findings) == 1
    assert "Secret pattern:" in txt_findings[0][1]

    wb = openpyxl.Workbook()
    wb.active["A1"] = aws_key
    xlsx_file = tmp_path / "creds.xlsx"
    wb.save(xlsx_file)
    wb.close()
    xlsx_findings = scan_xlsx_file(xlsx_file)
    assert len(xlsx_findings) == 1
    assert "Secret pattern:" in xlsx_findings[0][1]

    # 2. Git repo staged & history detection
    repo = tmp_path / "secret_repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)

    env_file = repo / "app.env"
    env_file.write_text(f"AWS={aws_key}\n", encoding="utf-8")
    subprocess.run(["git", "add", "app.env"], cwd=repo, check=True)

    staged = scan_git_staged(repo)
    assert "app.env" in staged
    assert any("Secret pattern:" in item[1] for item in staged["app.env"])

    subprocess.run(["git", "commit", "-m", f"chore: using {gh_token}"], cwd=repo, check=True)
    hist = scan_git_history(repo)
    assert any(loc == "commit-message" and "Secret pattern:" in leak for _, loc, leak in hist)
    assert any(loc != "commit-message" and "Secret pattern:" in leak for _, loc, leak in hist)


def test_security_cli_main_and_scan_flag(tmp_path: Path) -> None:
    """Verify main() supports --help and --scan <path> for files, dirs, missing, and dirty targets."""
    assert main(["--help"]) == 0
    assert main(["--scan"]) == 1
    assert main(["--scan", str(tmp_path / "missing.py")]) == 1

    clean_file = tmp_path / "safe.py"
    clean_file.write_text("CITY = (40.4168, -3.7038)\n", encoding="utf-8")
    assert main(["--scan", str(clean_file)]) == 0
    assert main(["--scan", str(tmp_path)]) == 0

    aws_key = "AKIA" + "IOSFODNN7EXAMPLE"
    dirty_file = tmp_path / "leak.py"
    dirty_file.write_text(f"KEY = '{aws_key}'\n", encoding="utf-8")
    assert main(["--scan", str(dirty_file)]) == 1
    assert main(["--scan", str(tmp_path)]) == 1


def test_find_secret_leaks_and_check_privacy_redact_raw_values(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ensure secret detection and check_privacy console output never log raw secrets or CUPS."""
    gh_token = "ghp_" + "b" * 36
    aws_key = "AKIA" + "IOSFODNN7EXAMPLE"

    secret_findings = find_secret_leaks(f"token={gh_token} key={aws_key}")
    assert secret_findings == [
        "Secret pattern: AWS access key",
        "Secret pattern: GitHub token",
    ]
    for finding in secret_findings:
        assert gh_token[:12] not in finding
        assert aws_key not in finding

    dirty_file = tmp_path / "dirty_log_test.txt"
    dirty_file.write_text(
        f"secret={gh_token}\ncups={PROHIBITED_SAMPLE_CUPS}\n",
        encoding="utf-8",
    )

    assert check_privacy(scan_path=dirty_file) == 1
    out_file = capsys.readouterr().out
    assert "(redacted)" in out_file
    assert gh_token[:12] not in out_file
    assert PROHIBITED_SAMPLE_CUPS not in out_file

    assert check_privacy(scan_path=tmp_path) == 1
    out_dir = capsys.readouterr().out
    assert "(redacted)" in out_dir
    assert gh_token[:12] not in out_dir
    assert PROHIBITED_SAMPLE_CUPS not in out_dir


def test_check_privacy_workspace_staged_and_history_redact_raw_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify category labels and redaction across workspace, staged, and git history logs."""
    for label, _pattern in SECRET_PATTERN_RULES:
        assert _describe_violation_category(f"Secret pattern: {label}") == (
            f"Prohibited secret ({label})"
        )

    gh_token = "ghp_" + "c" * 36
    repo = tmp_path / "audit_repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)

    leak_file = repo / "leak.env"
    leak_file.write_text(
        f"TOKEN={gh_token}\nCUPS={PROHIBITED_SAMPLE_CUPS}\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "leak.env"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-m", f"chore: leaked {gh_token} and {PROHIBITED_SAMPLE_CUPS}"],
        cwd=repo,
        check=True,
    )

    # Also keep an un-committed staged leak for staged_only check
    staged_file = repo / "staged.env"
    staged_file.write_text(f"TOKEN={gh_token}\n", encoding="utf-8")
    subprocess.run(["git", "add", "staged.env"], cwd=repo, check=True)

    monkeypatch.chdir(repo)
    clear_private_signatures_cache()

    assert check_privacy(include_history=False) == 1
    out_workspace = capsys.readouterr().out
    assert "(redacted)" in out_workspace
    assert "Prohibited secret (GitHub token)" in out_workspace
    assert "Prohibited CUPS identifier" in out_workspace
    assert gh_token[:12] not in out_workspace
    assert PROHIBITED_SAMPLE_CUPS not in out_workspace

    assert check_privacy(staged_only=True) == 1
    out_staged = capsys.readouterr().out
    assert "(redacted)" in out_staged
    assert "Prohibited secret (GitHub token)" in out_staged
    assert gh_token[:12] not in out_staged
    assert PROHIBITED_SAMPLE_CUPS not in out_staged

    assert check_privacy(include_history=True) == 1
    out_history = capsys.readouterr().out
    assert "(redacted)" in out_history
    assert "leak.env" in out_history
    assert gh_token[:12] not in out_history
    assert PROHIBITED_SAMPLE_CUPS not in out_history
