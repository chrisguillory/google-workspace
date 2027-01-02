from unittest.mock import Mock

import pytest

from core.server import list_google_accounts


@pytest.mark.asyncio
async def test_list_google_accounts(monkeypatch):
    store = Mock()
    monkeypatch.setattr("auth.credential_store.get_credential_store", lambda: store)
    store.list_users.return_value = []
    assert "No authenticated" in await list_google_accounts()
    store.list_users.return_value = ["one@example.com", "two@example.com"]
    result = await list_google_accounts()
    assert all(email in result for email in store.list_users.return_value)
    store.list_users.side_effect = NotImplementedError
    assert "does not support" in await list_google_accounts()
