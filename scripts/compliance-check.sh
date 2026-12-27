#!/usr/bin/env bash
# M0 合规自检：扫描待提交文件是否出现患者信息、内网地址或生产凭据。
# 用法：bash scripts/compliance-check.sh [repo_root]
# 退出码：0 = PASS（0 findings），1 = FAIL 或基线缺失。
set -euo pipefail
ROOT="${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
python3 - "$ROOT" <<'PY'
import os, re, sys

root = os.path.abspath(sys.argv[1])
EXCLUDE_DIRS = {'.git', 'node_modules', 'target', 'dist', 'build', '.venv', '__pycache__',
                'processed', 'raw'}  # .gitignore 排除的产物目录不入检（非待提交）
EXCLUDE_FILES = {'compliance-check.sh', '.env'}  # .env 已 gitignore（本地凭据）
ALLOW_MARK = 'compliance-check: allow'
BINARY_EXTS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.pdf', '.zip', '.gz', '.tar', '.jar',
               '.class', '.pyc', '.woff', '.woff2', '.ttf', '.ico', '.mp4', '.mp3', '.exe', '.so', '.dylib'}
MAX_BYTES = 2 * 1024 * 1024

def id_valid(s):
    w = [7,9,10,5,8,4,2,1,6,3,7,9,10,5,8,4,2]
    check = '10X98765432'
    try:
        return check[sum(int(s[i])*w[i] for i in range(17)) % 11] == s[17].upper()
    except ValueError:
        return False

RULES = [
    ('CN_ID_CARD', re.compile(r'(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)'),
     lambda m: id_valid(m.group(0))),
    ('CN_MOBILE', re.compile(r'(?<!\d)1[3-9]\d{9}(?!\d)'),
     lambda m: not re.fullmatch(r'1[3-9]0{9}|1[3-9]123456789|1[3-9]\d{2}00000000', m.group(0))),
    ('PRIVATE_OR_INTERNAL_HOST', re.compile(r'(?i)(?:https?://)?(?:192\.168\.|10\.|172\.(?:1[6-9]|2\d|3[01])\.)\d{1,3}\.\d{1,3}|[a-z0-9-]+\.(?:his|hospital|internal|lan|corp)\b'),
     lambda m: True),
    ('PATIENT_FIELD', re.compile(r'(?:患者姓名|身份证号|就诊号|住院号|门诊号|病历号)\s*[:：=]\s*\S+'),
     lambda m: True),
    ('HARDCODED_CREDENTIAL', re.compile(r'(?i)(?:password|passwd|api[_-]?key|secret|access[_-]?token)\s*[:=]\s*[\'"]?[A-Za-z0-9_\-]{8,}'),
     lambda m: True),
    ('INTERNAL_PATH', re.compile(r'(?:/[\w.-]+){2,}/(?:workspace|dev)/[\w./-]*'),
     lambda m: True),
    ('TASK_CODE', re.compile(r'(?<![\w.])[WH]\.\d{2,3}(?![\w.])'),
     lambda m: True),
]

findings = []
scanned = 0
for dirpath, dirnames, filenames in os.walk(root):
    dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS)
    for name in sorted(filenames):
        if name in EXCLUDE_FILES:
            continue
        ext = os.path.splitext(name)[1].lower()
        if ext in BINARY_EXTS:
            continue
        p = os.path.join(dirpath, name)
        if os.path.getsize(p) > MAX_BYTES:
            continue
        try:
            with open(p, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        except (UnicodeDecodeError, OSError):
            continue
        scanned += 1
        rel = os.path.relpath(p, root)
        for lineno, line in enumerate(lines, 1):
            if ALLOW_MARK in line:
                continue
            for code, pat, keep in RULES:
                for m in pat.finditer(line):
                    if keep(m):
                        findings.append((rel, lineno, code, m.group(0)[:60]))

# 基线校验
baseline_errors = []
gitignore = os.path.join(root, '.gitignore')
if not os.path.exists(gitignore):
    baseline_errors.append('missing .gitignore')
else:
    gi = open(gitignore, encoding='utf-8').read()
    for must in ('data/raw/', '.env'):
        if must not in gi:
            baseline_errors.append(f'.gitignore missing {must}')
readme = os.path.join(root, 'README.md')
if not os.path.exists(readme) or '不构成诊疗建议' not in open(readme, encoding='utf-8').read():
    baseline_errors.append('README.md missing disclaimer (不构成诊疗建议)')

print(f'scanned files: {scanned}')
for rel, lineno, code, hit in findings:
    print(f'  FAIL {rel}:{lineno} [{code}] {hit}')
for e in baseline_errors:
    print(f'  FAIL [BASELINE] {e}')
total = len(findings) + len(baseline_errors)
print(f'PASS: 0 findings' if total == 0 else f'FAIL: {total} findings')
sys.exit(1 if total else 0)
PY
