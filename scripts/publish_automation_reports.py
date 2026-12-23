"""Publish committed reports, regenerating only a conflicting derived dashboard."""
import os
import subprocess
import sys

PANEL = "previews/automacoes/painel-relatorios-diarios.html"


def run(*args, **kwargs):
    return subprocess.run(args, text=True, **kwargs)


def main():
    for attempt in range(3):
        pulled = run("git", "pull", "--rebase", "origin", "gh-pages")
        if pulled.returncode:
            conflicts = run("git", "diff", "--name-only", "--diff-filter=U", capture_output=True, check=True).stdout.splitlines()
            if conflicts != [PANEL]:
                raise SystemExit("Conflito fora do painel gerado. Publicação interrompida para preservar os dados.")
            run(sys.executable, "scripts/generate_cloud_automation_report.py", check=True)
            run("git", "add", "--", PANEL, check=True)
            run("git", "-c", "core.editor=true", "rebase", "--continue", check=True)
        pushed = run("git", "push", "origin", "HEAD:gh-pages", capture_output=True)
        print(pushed.stdout, end="")
        print(pushed.stderr, end="", file=sys.stderr)
        if pushed.returncode == 0:
            return
        if not any(reason in pushed.stderr for reason in ("non-fast-forward", "fetch first")):
            raise SystemExit(pushed.returncode)
    raise SystemExit("O repositório mudou durante três tentativas. Relatórios preservados; publicação pendente.")


if __name__ == "__main__":
    main()
