"""Exercise the installed entry point and its newly packaged UI without real hardware."""

import json
import os
import re
import secrets
import socket
import subprocess
import sys
import sysconfig
import tempfile
import time
from importlib.metadata import version
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pitblu_app


def fetch(base: str, path: str, token: str | None = None) -> bytes:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with urlopen(Request(base + path, headers=headers), timeout=3) as response:
        assert response.status == 200, path
        return response.read()


def main() -> None:
    assert Path(pitblu_app.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert version("pitblu-app") == pitblu_app.__version__
    executable = Path(sysconfig.get_path("scripts")) / (
        "pitblu-app.exe" if os.name == "nt" else "pitblu-app"
    )
    assert executable.is_file()
    command = [str(executable)]
    if os.name == "nt":
        # pip's Windows launcher spawns another Python process. Load the installed
        # console entry point directly to retain a single process for safe cleanup.
        command = [
            sys.executable,
            "-c",
            "from importlib.metadata import distribution; "
            "next(e for e in distribution('pitblu-app').entry_points "
            "if e.group == 'console_scripts' and e.name == 'pitblu-app').load()()",
        ]
    token = secrets.token_hex(32)
    with (
        tempfile.TemporaryDirectory(prefix="pitblu-wheel-") as directory,
        socket.socket() as offline,
    ):
        # Reserve a local, deliberately non-listening port for the unavailable gateway.
        offline.bind(("127.0.0.1", 0))
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        env = {key: value for key, value in os.environ.items() if not key.startswith("PITBLU_")}
        env.update(
            PITBLU_APP_DATABASE=str(Path(directory) / "state.sqlite3"),
            PITBLU_APP_BIND="127.0.0.1",
            PITBLU_APP_PORT=str(port),
            PITBLU_APP_OPERATOR_TOKEN=token,
            PITBLU_APP_DISPLAY_TOKEN=secrets.token_hex(32),
            PITBLU_CORE_URL=f"http://127.0.0.1:{offline.getsockname()[1]}",
        )
        base = f"http://127.0.0.1:{port}"
        service = subprocess.Popen(
            command,
            cwd=directory,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        failed = True
        try:
            deadline = time.monotonic() + 30
            while True:
                if service.poll() is not None:
                    raise RuntimeError("Installed service exited during startup")
                try:
                    assert json.loads(fetch(base, "/health")) == {"status": "ok"}
                    break
                except (URLError, TimeoutError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError(
                            "Installed service did not become healthy in 30s"
                        ) from None
                    time.sleep(0.2)

            try:
                fetch(base, "/api/v1/system")
            except HTTPError as error:
                assert error.code == 401
            else:
                raise AssertionError("Installed API accepted an unauthenticated request")
            system = json.loads(fetch(base, "/api/v1/system", token))
            assert system["version"] == pitblu_app.__version__
            index = fetch(base, "/").decode()
            assert fetch(base, "/display").decode() == index
            assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', index)
            assert any(asset.endswith(".js") for asset in assets)
            assert any(asset.endswith(".css") for asset in assets)
            for asset in assets:
                assert fetch(base, asset), asset
            assert json.loads(fetch(base, "/manifest.webmanifest"))["start_url"] == "/"
            assert fetch(base, "/sw.js")
            failed = False
        finally:
            if service.poll() is None:
                service.terminate()
            try:
                output, _ = service.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                service.kill()
                output, _ = service.communicate(timeout=10)
            if failed:
                print(output, file=sys.stderr)
    print("Installed wheel: version, health, API authentication and packaged PWA OK")


if __name__ == "__main__":
    main()
