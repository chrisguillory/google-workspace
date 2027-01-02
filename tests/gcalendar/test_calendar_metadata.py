"""Calendar metadata and secondary calendar deletion on the fork."""

from inspect import unwrap
from unittest.mock import Mock

import pytest

from core.utils import UserInputError
from gcalendar.calendar_tools import delete_calendar, update_calendar


@pytest.mark.asyncio
async def test_update_patches_only_supplied_fields():
    service = Mock()
    patch = service.calendars.return_value.patch
    patch.return_value.execute.return_value = {"summary": "Trips"}
    result = await unwrap(update_calendar)(
        service, "me@example.com", "trips", summary="Trips", location="", timezone="UTC"
    )
    patch.assert_called_once_with(
        calendarId="trips", body={"summary": "Trips", "location": "", "timeZone": "UTC"}
    )
    assert "Trips" in result


@pytest.mark.asyncio
async def test_delete_only_secondary_calendar():
    service = Mock()
    delete = unwrap(delete_calendar)
    with pytest.raises(UserInputError, match="primary"):
        await delete(service, "me@example.com", "primary")
    service.calendars.assert_not_called()
    await delete(service, "me@example.com", "trips")
    service.calendars.return_value.delete.assert_called_once_with(calendarId="trips")
    service.calendars.return_value.delete.return_value.execute.assert_called_once_with()
