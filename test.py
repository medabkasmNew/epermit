#!/usr/bin/env python
"""
ePermit auth test suite — remaining tests.

Covers:
  1. Login empty password              → 400
  2. Logout wrong type (int)           → 400
  3. Profile GET no token              → 401
  4. Profile POST                      → 405
  5. Profile DELETE                    → 405
  6. Whoami with EXPIRED access token  → 401
  7. Refresh (valid refresh)           → 200
  8. Whoami with NEW access            → 200
  9. Change password (valid)           → 200
 10. Login OLD password after change   → 400
 11. Login NEW password after change   → 200
 12. Whoami with OLD access after change → 200  (proves Option A: tokens survive)

STATE-CHANGING: this script temporarily changes the user's password. By
default it reverts at the end. If the script is killed mid-run, the password
may stay changed — pass --current-password <new> on the next run.

Requires:
    pip install requests

Usage:
    cd /path/to/epermit          # directory containing manage.py
    python test_auth.py

    # Optional:
    python test_auth.py --project-dir C:/path/to/epermit
    python test_auth.py --current-password mohamed2016# --new-password NewPass123!
"""
import argparse
import subprocess
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: pip install requests")
    sys.exit(1)

BASE_URL = "http://127.0.0.1:8000/api/accounts"
BADGE = "1111"


def http(method, path, token=None, body=None):
    h = {"Content-Type": "application/json"} if body is not None else {}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return requests.request(method, f"{BASE_URL}{path}", json=body, headers=h, timeout=15)


def login(password):
    return http("POST", "/login/", body={"badge_number": BADGE, "password": password})


def run_manage(project_dir, code):
    return subprocess.run(
        [sys.executable, "manage.py", "shell", "-c", code],
        cwd=str(project_dir),
        capture_output=True,
        text=True,
        timeout=30,
    )


def clear_throttle(project_dir):
    r = run_manage(project_dir, "from django.core.cache import cache; cache.clear()")
    return r.returncode == 0


def make_expired_access_token(project_dir):
    code = (
        "from datetime import timedelta\n"
        "from django.contrib.auth import get_user_model\n"
        "from rest_framework_simplejwt.tokens import AccessToken\n"
        f"u = get_user_model().objects.get(badge_number='{BADGE}')\n"
        "t = AccessToken.for_user(u)\n"
        "t.set_exp(lifetime=timedelta(seconds=-1))\n"
        "print('TOKEN=' + str(t))\n"
    )
    r = run_manage(project_dir, code)
    for line in r.stdout.splitlines():
        if line.startswith("TOKEN="):
            return line[len("TOKEN="):].strip()
    return None


def check(name, expected, resp):
    ok = resp.status_code == expected
    return (ok, name, expected, resp.status_code, resp.text[:160])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project-dir", default=".")
    ap.add_argument("--current-password", default="mohamed2016#")
    ap.add_argument("--new-password", default="NewPass123!")
    ap.add_argument("--skip-cache-clear", action="store_true")
    ap.add_argument("--skip-revert", action="store_true")
    args = ap.parse_args()

    project_dir = Path(args.project_dir).resolve()
    print(f"Project dir: {project_dir}")
    print(f"Base URL:    {BASE_URL}")
    print(f"Badge:       {BADGE}")
    print()

    # ---- setup ----
    if not args.skip_cache_clear:
        if clear_throttle(project_dir):
            print("[setup] Throttle buckets cleared.")
        else:
            print("[setup] WARN: cache clear failed — some tests may 429.")

    r = login(args.current_password)
    if r.status_code != 200:
        print(f"[setup] FATAL: cannot login with {args.current_password!r}: "
              f"{r.status_code} {r.text[:200]}")
        return 2
    tokens = r.json()["data"]
    access = tokens["access"]
    refresh = tokens["refresh"]
    print(f"[setup] Logged in as {BADGE}\n")

    results = []

    # ---- 1. login empty password ----
    r = login("")
    results.append(check("Login empty password → 400", 400, r))

    # ---- 2. logout wrong type (5d) ----
    r = http("POST", "/logout/", body={"refresh": 123})
    results.append(check("Logout wrong type (int) → 400", 400, r))

    # ---- 3. profile GET no token ----
    r = http("GET", "/profile/")
    results.append(check("Profile GET no token → 401", 401, r))

    # ---- 4, 5. profile POST / DELETE ----
    r = http("POST", "/profile/", token=access)
    results.append(check("Profile POST → 405", 405, r))
    r = http("DELETE", "/profile/", token=access)
    results.append(check("Profile DELETE → 405", 405, r))

    # ---- 6, 7, 8. expired access token flow ----
    expired = make_expired_access_token(project_dir)
    if expired:
        r = http("GET", "/whoami/", token=expired)
        results.append(check("Whoami with expired access → 401", 401, r))

        r = http("POST", "/refresh/", body={"refresh": refresh})
        results.append(check("Refresh (valid refresh) → 200", 200, r))

        if r.status_code == 200:
            new_access = r.json()["data"]["access"]
            r = http("GET", "/whoami/", token=new_access)
            results.append(check("Whoami with new access → 200", 200, r))
    else:
        print("[SKIP] could not mint expired access token")

    # ---- 9-12. change-password flow ----
    r = http("POST", "/change-password/", token=access, body={
        "current_password": args.current_password,
        "new_password": args.new_password,
    })
    results.append(check("Change password (valid) → 200", 200, r))

    if r.status_code == 200:
        r = login(args.current_password)
        results.append(check("Login OLD password after change → 400", 400, r))

        r = login(args.new_password)
        results.append(check("Login NEW password after change → 200", 200, r))

        r = http("GET", "/whoami/", token=access)
        results.append(check("Whoami with OLD access after change → 200", 200, r))

        # revert
        if not args.skip_revert:
            r = login(args.new_password)
            if r.status_code == 200:
                new_access = r.json()["data"]["access"]
                r = http("POST", "/change-password/", token=new_access, body={
                    "current_password": args.new_password,
                    "new_password": args.current_password,
                })
                if r.status_code == 200:
                    print(f"[setup] Password reverted to {args.current_password!r}")
                else:
                    print(f"[setup] WARN: revert failed: {r.status_code} {r.text[:120]}")

    # ---- report ----
    print()
    print("=" * 72)
    print("REPORT")
    print("=" * 72)
    npass = 0
    for ok, name, exp, act, body in results:
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}  (expected {exp}, got {act})")
        if not ok:
            print(f"       body: {body}")
        npass += 1 if ok else 0
    print("-" * 72)
    print(f"RESULT: {npass}/{len(results)} passed")
    return 0 if npass == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())