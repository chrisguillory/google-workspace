"""Exercise a live complete-tier server after its import paths disappear."""

import asyncio
import json
from pathlib import Path
import shutil
import sys
import sysconfig

from mcp import ClientSession, StdioServerParameters, stdio_client
import pytest

from auth.scopes import SCOPES
from tests.helpers import _make_minimal_pdf


# -IS skips editable-install hooks and the original site-packages. Only the
# checkout copy and its removable site-packages link supply non-stdlib imports.
_BOOTSTRAP = """
import sys
sys.path[:0] = sys.argv[1:3]
sys.argv = ["main.py", "--tool-tier", "complete"]

import httplib2
import main

def request(self, uri, *args, **kwargs):
    if "alt=media" in uri:
        with open("example.pdf", "rb") as pdf:
            body = pdf.read()
    elif "/drive/v3/files/" in uri:
        body = b'{"name":"example.pdf","mimeType":"application/pdf","id":"test"}'
    else:
        body = b'{}'
    return httplib2.Response({"status": "200"}), body

httplib2.Http.request = request
main.main()
"""


@pytest.mark.asyncio
async def test_stdio_survives_checkout_update(tmp_path):
    root = Path(__file__).resolve().parents[1]
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    shutil.copy(root / "main.py", checkout)
    for init in root.glob("*/__init__.py"):
        source = init.parent
        if source.name == "tests":
            continue
        shutil.copytree(
            source, checkout / source.name, ignore=shutil.ignore_patterns("__pycache__")
        )
    packages = checkout / "site-packages"
    packages.symlink_to(sysconfig.get_path("purelib"), target_is_directory=True)

    email = "test@example.com"
    credentials = tmp_path / "credentials"
    credentials.mkdir()
    (credentials / f"{email}.json").write_text(
        json.dumps({"token": "fake", "scopes": SCOPES})
    )
    (tmp_path / "example.pdf").write_bytes(_make_minimal_pdf())
    params = StdioServerParameters(
        command=sys.executable,
        args=["-IS", "-c", _BOOTSTRAP, str(checkout), str(packages)],
        cwd=tmp_path,
        env={
            "WORKSPACE_MCP_PORT": "0",
            "WORKSPACE_MCP_CREDENTIALS_DIR": str(credentials),
            "HOME": str(tmp_path),
        },
    )
    async with (
        asyncio.timeout(45),
        stdio_client(params) as streams,
        ClientSession(*streams) as client,
    ):
        await client.initialize()
        checkout.rename(tmp_path / "previous")
        await client.list_tools()
        for name, args, expected in [
            ("list_google_accounts", {}, email),
            ("list_calendars", {"user_google_email": email}, "No calendars found"),
            ("list_gmail_labels", {"user_google_email": email}, "No labels found"),
            (
                "get_drive_file_content",
                {"user_google_email": email, "file_id": "test"},
                "Hello World",
            ),
        ]:
            result = await client.call_tool(name, args)
            assert not result.is_error, result.content
            assert expected in result.content[0].text

        # Trigger FastMCP's Rich traceback rendering as well as successful calls.
        invalid = await client.call_tool(
            "get_script_project", {"user_google_email": email, "action": "invalid"}
        )
        assert invalid.is_error
        assert "Invalid action" in invalid.content[0].text
