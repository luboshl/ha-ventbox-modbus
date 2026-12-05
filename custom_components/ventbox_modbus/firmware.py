"""Read optional device data from the Ventbox web interface."""

import re

from aiohttp import ClientError, ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

WEB_PORT = 80


async def _async_read_json(hass, host, path):
    url = URL.build(scheme="http", host=host, port=WEB_PORT, path=path)
    try:
        session = async_get_clientsession(hass)
        async with session.get(
            url, timeout=ClientTimeout(total=2), allow_redirects=False
        ) as response:
            if response.status != 200:
                return None
            data = await response.json(content_type=None)
    except (ClientError, OSError, ValueError):
        return None

    return data if isinstance(data, dict) else {}


# Read each page once per refresh. Some devices serve one HTTP request at a time.
async def async_read_web_data(hass, config):
    paths = ["Index", "Info", "Infoeng", "ServisInf", "Infohc", "Infolog"]
    result = {}
    for page in paths:
        payload = await _async_read_json(hass, config["host"], f"/readData{page}")
        if payload:
            result.update(((page, field), value) for field, value in payload.items())
    return result


async def async_read_firmware(hass, host):
    data = await _async_read_json(hass, host, "/readTitVerIndex")
    version = data.get("oVersion") if data else None
    if isinstance(version, str) and (
        match := re.fullmatch(r"(?:ver\s+)?V(\d+(?:\.\d+)+)", version.strip(), re.I)
    ):
        return f"V{match[1]}"
    return None
