# CLAUDE.md

## Repository and release sync

This is the live Google Workspace MCP fork of [taylorwilsdon/google_workspace_mcp](https://github.com/taylorwilsdon/google_workspace_mcp), synced to **v2.11.2** (Python 3.11+, FastMCP 4).

- `origin` is `chrisguillory/google-workspace`. Push feature branches and open PRs against this fork's `main`.
- `upstream` is `taylorwilsdon/google_workspace_mcp`. Fetch releases here.

Preserve both histories with a merge as in the September 28 sync. Capture the complete MCP tool schemas on the old branch first. For example, with a clean checkout and the target tag in `release`:

```bash
git fetch origin main
git switch -c "sync/$release" origin/main
git fetch upstream tag "$release"
git merge --no-ff --no-commit "$release"
```

Resolve overlaps in favor of the release when it covers the fork behavior and tests.
Review `git diff "$release"` for the remaining customizations. Run the checks below,
commit the merge and push only the new branch. Use a merge commit when landing the PR
so the next sync sees the release as an ancestor.

## Fork tools and replacements

| Original tool | Current call | Module | Minimum tier |
|---|---|---|---|
| `list_google_accounts` | Same name, no arguments. Lists stored account emails. | `core/server.py` | gmail.core |
| `update_calendar` | Same name. Patch one or more of summary, description, timezone and location. | `gcalendar/calendar_tools.py` | calendar.extended |
| `manage_calendar_sharing` | Upstream `manage_calendar`. Map list/add/update/remove to list_sharing/share/update_sharing/unshare respectively. Creation uses action create. | `gcalendar/calendar_tools.py` | calendar.extended |
| `move_event` | Upstream `manage_event(action="move")`. Pass source as `calendar_id`, plus `event_id` and an explicit `destination_calendar_id`. | `gcalendar/calendar_tools.py` | calendar.core |
| `delete_calendar` | Same name. Deletes secondary calendars and rejects `primary`. | `gcalendar/calendar_tools.py` | calendar.complete |

The release also supplies case-insensitive account lookup, refresh and session binding protections, and the Docs writer's multi-paragraph list and UTF-16 handling. Keep their upstream regression tests.

## Tool pattern (v2.11.2)

Use the shared server in `core/server.py`. The function name becomes the tool name.
The server takes the description from the docstring above `Args:`. Document each public
argument there and use typed parameters for the input schema. Calendar writes follow
this pattern:

```python
@server.tool(
    title="Delete Calendar",
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=True,
    ),
)
@handle_http_errors("delete_calendar", service_type="calendar")
@require_google_service("calendar", "calendar")
async def delete_calendar(service, user_google_email: str, calendar_id: str) -> str:
    ...
```

- Set annotations for the operation. Pass `is_read_only=True` to the error handler for reads. Raise `UserInputError` for invalid input and run blocking API calls via `asyncio.to_thread`.
- `auth/service_decorator.py` injects the service. Use `calendar_read` for reads, `calendar_events` for event writes including moves, and `calendar` for calendar metadata, deletion and sharing. Local account discovery uses the credential store directly.
- Assign each name once in `core/tool_tiers.yaml`. Tiers accumulate from core through extended to complete. `core/tool_registry.py` filters registered tools.

Route each tool in `skills/managing-google-workspace/SKILL.md` and document its parameters under `references/` in that directory. The skill sync tests compare both with registered tools.

## OAuth callback port

`auth/port_resolver.py` probes the preferred port and fallback range. Set
`WORKSPACE_MCP_PORT=0` to choose an ephemeral port. The resolver writes the concrete
port into the environment for the redirect URI and callback listener. A pinned redirect
URI uses its configured port.

## Dev checks

```bash
uv sync --locked
uv run ruff check
uv run ruff format --check
uv run pytest
uv run main.py --tool-tier complete
```

For the last command use an MCP stdio client to initialize and call `tools/list`.
Compare names and input schemas against the previous build and document migrations in the PR.

## Backups & preservation

Pre-/cross-sync states are preserved as branches on `origin` (GitHub), so local copies are
disposable:

- `backup/custom-main-pre-upstream` — our pre-upstream custom main (`098d03b`)
- `backup/origin-v1.19-sync` — a prior independent v1.19.0 sync that had been on `origin/main`
- `backup/pre-sync-main` — earlier pre-sync snapshot (`098d03b`)
- `backup/m4-uncommitted-e902e89`, `backup/m4-sync-upstream-stash` — M4 local WIP captured during the mesh sync

## Mesh

The Mac mesh (M2/M3/M4) syncs from origin via `claude-remote-bash`. M5 is not a
workspace-mcp host. After syncing, restart the server and reconnect from the Claude
client with `/mcp reconnect google-workspace`.
