import hashlib, hmac, json
from urllib.parse import parse_qsl
from fastapi import Header, HTTPException
from app.config import settings

def validate_init_data(init_data: str, bot_token: str) -> dict:
    parsed = dict(parse_qsl(init_data, strict_parsing=True))
    got_hash = parsed.pop("hash", None)
    if not got_hash: raise ValueError("no hash")
    dcs = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, got_hash): raise ValueError("bad hash")
    return json.loads(parsed["user"]) if "user" in parsed else {}

async def get_current_user(x_init_data: str = Header(..., alias="X-Telegram-Init-Data")) -> dict:
    try:
        user = validate_init_data(x_init_data, settings.BOT_TOKEN)
    except Exception as e:
        raise HTTPException(401, f"Invalid initData: {e}")
    if not user.get("id"): raise HTTPException(401, "No user")
    return user
