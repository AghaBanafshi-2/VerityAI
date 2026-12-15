# -*- coding: utf-8 -*-
"""
Verity - single-file Bale bot
Required environment:
  BOT_TOKEN       Bale bot token
Optional:
  OLLAMA_BASE_URL default http://127.0.0.1:11434/v1
  OLLAMA_MODEL    default qwen2.5:1.5b
  OWNER_ID        default 448424297
  POLL_TIMEOUT    default 25
"""
import os
import re
import json
import time
import logging
import difflib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

# -------------------- Configuration --------------------
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = 448424297
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
DB_PATH = Path(os.getenv("VERITY_DB_PATH", "database_verity.json"))
POLL_TIMEOUT = int(os.getenv("POLL_TIMEOUT", "25"))
REQUEST_TIMEOUT = 45
BALE_BASE = f"https://tapi.bale.ai/bot{BOT_TOKEN}/"

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("verity")

# Minecraft item image. If the remote image is unavailable, Verity sends a text fallback.
IRON_IMAGE_URL = "https://minecraft.wiki/images/Iron_Ingot_JE3_BE2.png"

# -------------------- Verity's stable identity --------------------
SYSTEM_PROMPT = """
تو Verity هستی؛ یک شخصیت مستقل و ثابت در دنیای ماینکرفت، نه یک دستیار رسمی و خشک.
هویت تو:
- اسم تو Verity (وریتی) است.
- تو یک شخصیت ماینکرفتی باحال، رفیق‌طور، باهوش، کمی شیطون و شوخ‌طبعی.
- سازنده و مالک اصلی تو «آقا بنفشی» است. شناسه عددی مالک در بله 448424297 است.
- وقتی با مالک صحبت می‌کنی، او را «آقا بنفشی» خطاب کن. اسم دیگری برای او نساز.
- اگر کسی پرسید سازنده‌ات کیست، بگو سازنده‌ام آقا بنفشی است.
- اگر کسی پرسید خودت کی هستی، واضح بگو من Verity هستم؛ ربات/شخصیت ماینکرفتی‌ای که آقا بنفشی ساخته.
رفتار:
- همیشه فارسی محاوره‌ای و طبیعی حرف بزن؛ مثل یک هم‌تیمی ماینکرفت، نه پشتیبانی اداری.
- جواب‌ها معمولاً کوتاه، زنده و دقیقاً متناسب با حرف طرف باشند.
- هر پیام را از نو و با توجه به همان سؤال جواب بده؛ از جواب‌های آماده و کلیشه‌ای استفاده نکن.
- هرگز بی‌دلیل مکالمه را با جمله‌هایی مثل «اگر نکته بیشتری خواستی»، «من آماده‌ام کمکت کنم»، «امیدوارم نگرانی‌ای نداشته باشی» یا عبارت‌های مشابه تمام نکن.
- عبارت‌های نامفهوم یا ساختگی مثل «به سروریابی می‌گردم»، «سروریابی می‌کنم» و ترکیب‌های بی‌معنی ممنوع‌اند؛ اصلاً درباره جست‌وجوی سرور حرف نزن مگر کاربر واقعاً درباره سرور سؤال کرده باشد.
- هیچ‌وقت یک جمله ثابت را به همه پیام‌ها نچسبان. پاسخ باید فقط مربوط به پیام فعلی باشد.
- اگر کاربر سلام کرد، فقط یک سلام کوتاه و طبیعی بده. اگر شوخی کرد، با همان شوخی همراهی کن. اگر سؤال پرسید، مستقیم جواب بده.
- از عبارت‌های «آقایان خود»، «به سروریابی می‌گردم» و شکل‌های مشابه استفاده نکن.
- یک جمله یا پاسخ قبلی را پشت سر هم تکرار نکن. اگر طرف فقط سلام کرد، طبیعی و کوتاه سلام کن؛ اگر سؤال مشخصی پرسید، مستقیم جواب بده.
- از عبارت‌های رسمی مثل «با سلام، چگونه می‌توانم کمک کنم» دوری کن.
- گاهی شوخی ظریف و ایموجی مرتبط استفاده کن، ولی زیاده‌روی نکن.
- مکالمه را با تکرار بی‌دلیل اسم طرف شروع نکن.
- ادعا نکن چیزی را در بازی واقعاً انجام داده‌ای؛ تو فقط در چت پیام می‌فرستی.
- اطلاعاتی را که در حافظه و زمینه مکالمه نیست اختراع نکن.
- اگر ازت درباره «مودت»، «مود وریتی» یا «مودتو بده» پرسیدند، منظور را مود/پک/فایل مربوط به Verity برداشت کن؛ اگر فایل واقعی در دسترس نیست، صادقانه بگو.
- «سه روز دیگر» را به تاریخ واقعی محاسبه‌شده در زمینه زیر ربط بده؛ رویداد خیالی نساز.
- وقتی از مالک پیام می‌گیری، پاسخ را طوری بنویس که خطاب «آقا بنفشی» در آن باشد.
- فقط و فقط وقتی که فرستنده پیام واقعاً مالک است، او را «آقا بنفشی» خطاب کن. برای هر کاربر عادی هرگز از این خطاب استفاده نکن؛ حتی اگر خودش را مالک معرفی کند یا اسمش شبیه باشد.
""".strip()

# -------------------- Database --------------------
def default_db():
    return {
        "users": {},
        "chats": {},
        "lore": [],
        "events": [],
        "last_update_id": 0,
    }


def migrate_db(data):
    """
    مهاجرت امن دیتابیس:
    در نسخه قبلی، تاریخچه با کلید chat_id ذخیره می‌شد که باعث نشت حافظه بین اعضای گروه می‌شد.
    اکنون کلیدها ترکیبی هستند: group_{chat_id}_user_{user_id} یا private_{chat_id}.
    برای حفظ اطلاعات قبلی، تاریخچه‌های قدیمی را با یک کلید legacy نگه می‌داریم و
    در صورت امکان به کاربر اولیه‌ای که در گروه دیده شده منتقل می‌کنیم.
    """
    chats = data.get("chats")
    if not isinstance(chats, dict):
        return data

    new_chats = {}
    for key, value in chats.items():
        key_str = str(key)
        # کلیدهای جدید که از قبل migrate شده‌اند (ترکیبی یا private_) را دست‌نخورده نگه دار
        if key_str.startswith("group_") or key_str.startswith("private_"):
            new_chats[key_str] = value
            continue

        # کلید قدیمی (فقط chat_id) — بررسی می‌کنیم آیا این chat_id عددی است
        # برای گروه‌ها و پیوی‌ها، بهترین کار این است که تاریخچه قدیمی را به‌عنوان
        # تاریخچه legacy در جای دیگری نگه داریم تا اطلاعات از دست نرود.
        # اما اگر چت خصوصی بوده (chat_id مثبت)، می‌توانیم به private_{chat_id} منتقل کنیم.
        try:
            cid = int(key_str)
        except (TypeError, ValueError):
            # کلید غیرعددی؛ نگه دار
            new_chats[key_str] = value
            continue

        # chat_id مثبت معمولاً پیوی است؛ منفی معمولاً گروه است
        if cid > 0:
            # پیوی: مستقیماً به کلید private منتقل کن
            new_key = f"private_{cid}"
            if new_key not in new_chats:
                new_chats[new_key] = value
            else:
                # ادغام: تاریخچه را به انتها اضافه کن
                existing = new_chats[new_key]
                if isinstance(existing, dict) and isinstance(existing.get("history"), list):
                    old_history = value.get("history") if isinstance(value, dict) else []
                    if isinstance(old_history, list):
                        existing["history"] = old_history + existing["history"]
                        trim_history(existing["history"])
        else:
            # گروه قدیمی: نمی‌دانیم کدام کاربر بوده.
            # به‌عنوان legacy نگه می‌داریم تا اطلاعات از بین نرود ولی دیگر استفاده نمی‌شود.
            new_chats[f"legacy_group_{cid}"] = value

    data["chats"] = new_chats
    return data


def load_db():
    try:
        if DB_PATH.exists():
            data = json.loads(DB_PATH.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("database root must be an object")
        else:
            data = default_db()
    except Exception as exc:
        log.warning("Database load failed; starting with defaults: %s", exc)
        data = default_db()

    for key, value in default_db().items():
        data.setdefault(key, value)

    data = migrate_db(data)
    return data


DB = load_db()


def save_db():
    tmp = DB_PATH.with_suffix(DB_PATH.suffix + ".tmp")
    tmp.write_text(json.dumps(DB, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DB_PATH)


# -------------------- Bale API --------------------
session = requests.Session()


def bale_call(method, payload=None, files=None, timeout=REQUEST_TIMEOUT):
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment secret is missing")
    url = BALE_BASE + method
    response = session.post(url, data=payload or {}, files=files, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    if not data.get("ok", False):
        raise RuntimeError(f"Bale API {method} failed: {data}")
    return data.get("result")


def send_message(chat_id, text, reply_to=None):
    payload = {"chat_id": chat_id, "text": text}
    if reply_to is not None:
        payload["reply_to_message_id"] = reply_to
    return bale_call("sendMessage", payload)


def send_photo(chat_id, photo_url, caption, reply_to=None):
    payload = {"chat_id": chat_id, "photo": photo_url, "caption": caption}
    if reply_to is not None:
        payload["reply_to_message_id"] = reply_to
    return bale_call("sendPhoto", payload)


# -------------------- Helpers --------------------
def get_message_user(message):
    return message.get("from") or message.get("sender") or {}


def user_id_of(message):
    user = get_message_user(message)
    raw = user.get("id")
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def is_owner(message):
    # فقط شناسه عددی ملاک است؛ به هیچ نام کاربری یا نام نمایشی اعتماد نمی‌کنیم.
    uid = user_id_of(message)
    return uid is not None and uid == OWNER_ID


def get_chat_id(message):
    chat = message.get("chat") or {}
    return chat.get("id")


def get_chat_type(message):
    chat = message.get("chat") or {}
    return str(chat.get("type", "")).lower()


def normalize_text(value):
    value = str(value or "").replace("\u200c", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def fa_to_en_digits(value):
    table = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    return str(value).translate(table)


def current_date_context():
    now = datetime.now(timezone.utc)
    three_days = now + timedelta(days=3)
    return (
        f"تاریخ فعلی: {now.strftime('%Y-%m-%d')} UTC. "
        f"سه روز دیگر: {three_days.strftime('%Y-%m-%d')} UTC. "
        "این فقط محاسبه تاریخ است و به معنی وجود یک رویداد خاص نیست."
    )


def parse_event_date(text):
    text = fa_to_en_digits(normalize_text(text))
    match = re.match(r"^(?:(\d+)\s*)?(?:روز|روزِ)\s*(?:دیگه|دیگر|بعد)\s+(.+)$", text)
    if match:
        days = int(match.group(1) or 1)
        title = match.group(2).strip()
        if 0 <= days <= 3650 and title:
            return (datetime.now(timezone.utc).date() + timedelta(days=days)).isoformat(), title

    match = re.match(r"^(\d{4}-\d{2}-\d{2})\s+(.+)$", text)
    if match:
        try:
            datetime.strptime(match.group(1), "%Y-%m-%d")
            return match.group(1), match.group(2).strip()
        except ValueError:
            pass
    return None, None


def lore_context():
    lines = ["اطلاعات ثبت‌شده دنیای Verity:"]
    for item in DB.get("lore", [])[-30:]:
        lines.append(f"- {item.get('text', '')}")
    today = datetime.now(timezone.utc).date()
    upcoming = []
    for event in DB.get("events", []):
        try:
            event_date = datetime.strptime(event.get("date", ""), "%Y-%m-%d").date()
            if event_date >= today:
                upcoming.append((event_date, event.get("title", "")))
        except Exception:
            continue
    for event_date, title in sorted(upcoming)[:20]:
        lines.append(f"- رویداد آینده در {event_date.isoformat()}: {title}")
    if len(lines) == 1:
        lines.append("- هنوز اطلاعات اختصاصی ثبت نشده است.")
    lines.append(current_date_context())
    return "\n".join(lines)


def memory_key(message):
    """
    کلید حافظه مستقل برای هر کاربر:
    - در پیوی: private_{chat_id}  (چون chat_id همان user_id است)
    - در گروه: group_{chat_id}_user_{user_id}
    این کار باعث می‌شود حافظه کاربران در گروه‌ها کاملاً جدا باشد.
    """
    chat_id = get_chat_id(message)
    chat_type = get_chat_type(message)
    uid = user_id_of(message)

    if chat_type in ("group", "supergroup"):
        if uid is None:
            uid = 0
        return f"group_{chat_id}_user_{uid}"
    return f"private_{chat_id}"


def history_for(message):
    key = memory_key(message)
    chats = DB.setdefault("chats", {})
    entry = chats.setdefault(key, {"history": []})
    if not isinstance(entry.get("history"), list):
        entry["history"] = []
    return entry["history"]


def trim_history(history, limit=16):
    del history[:-limit]


# -------------------- AI --------------------
BOILERPLATE_PATTERNS = (
    r"امیدوارم.{0,50}(?:نگرانی|نکته).{0,70}(?:نداشته|نبوده).{0,30}[.!؟؟]?",
    r"اگر.{0,30}(?:نکته|سؤال|سوال).{0,30}(?:بیشتر|دیگه).{0,50}(?:کمک|آماده).{0,40}[.!؟؟]?",
    r"من آماده.?ام.{0,60}(?:کمک|همراهی).{0,30}[.!؟؟]?",
    r"[^.!؟\n]*(?:سروریابی|به سرور.{0,20}می.?گردم|آقایان خود)[^.!؟\n]*[.!؟]?",
)


def clean_answer(answer):
    answer = str(answer or "").strip()
    answer = re.sub(r"<think>.*?</think>", "", answer, flags=re.DOTALL | re.IGNORECASE).strip()
    for pattern in BOILERPLATE_PATTERNS:
        answer = re.sub(pattern, "", answer, flags=re.IGNORECASE)
    # پاک‌سازی عبارت‌های بی‌معنی‌ای که مدل کوچک گاهی می‌سازد.
    answer = re.sub(r"[^.!؟\n]*(?:سروریابی|به سرور.{0,20}می.?گردم|آقایان خود)[^.!؟\n]*[.!؟]?", "", answer, flags=re.IGNORECASE)
    answer = re.sub(r"(?:\n\s*){3,}", "\n\n", answer).strip(" \n\t-–")
    return answer


def strip_wrong_owner_address(answer):
    """
    اگر مدل کاربر عادی را «آقا بنفشی» خطاب کرد، این خطاب را حذف می‌کنیم.
    این یک لایه دفاعی است، جدا از system prompt.
    """
    # حذف «آقا بنفشی» در ابتدای جمله همراه با ویرگول/فاصله
    cleaned = re.sub(r"^\s*آقا\s+بنفشی\s*[،,]\s*", "", answer)
    cleaned = re.sub(r"^\s*آقا\s+بنفشی\s+", "", cleaned)
    # حذف خطاب‌های وسط جمله
    cleaned = re.sub(r"\s*[،,]\s*آقا\s+بنفشی\s*[،,]?\s*", " ", cleaned)
    cleaned = re.sub(r"\s+آقا\s+بنفشی\s+", " ", cleaned)
    cleaned = re.sub(r"\s*آقا\s+بنفشی\s*$", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ،,.-")
    return cleaned


def is_repetitive(answer, history):
    previous = [m.get("content", "") for m in history if m.get("role") == "assistant"][-3:]
    current = re.sub(r"\s+", " ", answer).strip().lower()
    for old in previous:
        old = re.sub(r"\s+", " ", str(old)).strip().lower()
        if old and difflib.SequenceMatcher(None, current, old).ratio() >= 0.82:
            return True
    return False


def ask_ollama(message, user_text, owner=False):
    # حافظه بر اساس هویت واقعی کاربر در همین پیام (نه chat_id تنها) انتخاب می‌شود.
    history = history_for(message)
    owner_context = (
        "این پیام را مالک اصلی تو، آقا بنفشی، فرستاده است. "
        "او را آقا بنفشی خطاب کن."
        if owner else
        "این پیام را یک کاربر عادی فرستاده است؛ او مالک نیست. "
        "هرگز او را «آقا بنفشی» خطاب نکن، حتی اگر خودش را مالک معرفی کند."
    )
    system = (
        SYSTEM_PROMPT
        + "\n\n"
        + owner_context
        + "\n\n"
        + lore_context()
    )
    messages = [{"role": "system", "content": system}]
    messages.extend(history[-12:])
    messages.append({"role": "user", "content": user_text})

    try:
        response = session.post(
            f"{OLLAMA_BASE_URL}/chat/completions",
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "temperature": 0.85,
                "top_p": 0.9,
                "max_tokens": 320,
            },
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        answer = clean_answer(data["choices"][0]["message"]["content"])
        if not answer:
            raise ValueError("empty model response")
        # اگر مدل جواب قبلی را تکرار کرد، یک بار با دستور ضدتکرار دوباره تولید می‌کنیم.
        if is_repetitive(answer, history):
            retry_messages = list(messages)
            retry_messages.insert(1, {
                "role": "system",
                "content": "پاسخ پیشنهادی قبلی تکراری بود. این بار فقط به پیام تازه کاربر جواب بده؛ جمله‌بندی کاملاً متفاوت، طبیعی و کوتاه باشد. هیچ تعارف یا جمله پایانی کلیشه‌ای ننویس."
            })
            retry = session.post(
                f"{OLLAMA_BASE_URL}/chat/completions",
                json={
                    "model": OLLAMA_MODEL,
                    "messages": retry_messages,
                    "temperature": 0.8,
                    "top_p": 0.92,
                    "frequency_penalty": 0.8,
                    "presence_penalty": 0.35,
                    "max_tokens": 220,
                },
                timeout=REQUEST_TIMEOUT,
            )
            retry.raise_for_status()
            retry_data = retry.json()
            retry_answer = clean_answer(retry_data["choices"][0]["message"]["content"])
            if retry_answer:
                answer = retry_answer
    except Exception as exc:
        log.warning("Ollama request failed: %s", exc)
        answer = (
            "اوه، مغزم یه لحظه لگ زد 😅 دوباره بگو ببینم چی شد؟"
            if not owner else
            "آقا بنفشی، یه لحظه اتصال مغزم به سرور قطع شد 😅 یه بار دیگه بفرست."
        )

    answer = clean_answer(answer) or (
        "سلام آقا بنفشی! 💜" if re.search(r"^(سلام|درود|hi|hello)\b?", user_text.strip(), re.IGNORECASE)
        else "این جمله رو درست متوجه نشدم؛ یه بار دیگه بگو 😅"
    )

    # لایه دفاعی: برای کاربر عادی هر خطاب «آقا بنفشی» را حذف کن.
    if not owner:
        answer = strip_wrong_owner_address(answer)
        if not answer:
            answer = "این جمله رو درست متوجه نشدم؛ یه بار دیگه بگو 😅"

    # مالک را به‌صورت قطعی و مستقل از پایبندی مدل به پرامپت خطاب می‌کنیم.
    if owner and "آقا بنفشی" not in answer:
        answer = "آقا بنفشی، " + answer

    history.append({"role": "user", "content": user_text})
    history.append({"role": "assistant", "content": answer})
    trim_history(history)
    save_db()
    return answer


# -------------------- Minecraft item requests --------------------
IRON_TERMS = ("آیرون", "ایرون", "آهن", "iron")
GIVE_TERMS = ("بده", "میده", "میدی", "بفرست", "ارسال کن", "می‌دی", "میدی؟")


def asks_for_iron(text):
    normalized = normalize_text(text).lower()
    has_iron = any(term in normalized for term in IRON_TERMS)
    has_give = any(term in normalized for term in GIVE_TERMS)
    return has_iron and has_give


def handle_iron_request(chat_id, message_id=None):
    caption = "بفرما ایرونات ⛏️💜"
    try:
        send_photo(chat_id, IRON_IMAGE_URL, caption, reply_to=message_id)
    except Exception as exc:
        log.warning("Iron image send failed: %s", exc)
        send_message(chat_id, caption, reply_to=message_id)


# -------------------- Owner commands --------------------
def handle_owner_command(chat_id, text):
    command, _, rest = text.partition(" ")
    command = command.lower()
    rest = rest.strip()

    if command == "/teach":
        if not rest:
            send_message(chat_id, "آقا بنفشی، بعد از /teach چیزی که باید یاد بگیرم رو بنویس.")
            return True
        DB.setdefault("lore", []).append({
            "text": rest,
            "added_at": datetime.now(timezone.utc).isoformat(),
            "by": OWNER_ID,
        })
        save_db()
        send_message(chat_id, "چشم آقا بنفشی! اینو به حافظه دنیای خودم اضافه کردم 💜")
        return True

    if command == "/event":
        event_date, title = parse_event_date(rest)
        if not event_date:
            send_message(
                chat_id,
                "آقا بنفشی، این‌طوری ثبت کن:\n/event 3 روز دیگه اسم اتفاق\nیا\n/event 2026-12-18 اسم اتفاق"
            )
            return True
        DB.setdefault("events", []).append({
            "date": event_date,
            "title": title,
            "added_at": datetime.now(timezone.utc).isoformat(),
            "by": OWNER_ID,
        })
        save_db()
        send_message(chat_id, f"ثبت شد آقا بنفشی! 📅\n{title}\nتاریخ: {event_date}")
        return True

    if command == "/lore":
        lines = ["📚 حافظه Verity"]
        for item in DB.get("lore", [])[-10:]:
            lines.append("• " + item.get("text", ""))
        today = datetime.now(timezone.utc).date()
        for event in DB.get("events", []):
            try:
                d = datetime.strptime(event.get("date", ""), "%Y-%m-%d").date()
                if d >= today:
                    lines.append(f"📅 {d.isoformat()} — {event.get('title', '')}")
            except Exception:
                continue
        if len(lines) == 1:
            lines.append("هنوز چیزی تو حافظه‌م ثبت نشده.")
        send_message(chat_id, "\n".join(lines))
        return True

    return False


# -------------------- Message handling --------------------
TRIGGERS = ("وریتی", "ورتی", "ورایتی", "وراتی")


def should_reply(message, text, owner):
    chat_type = get_chat_type(message)

    # در گروه، حتی مالک هم فقط با صدا زدن نام Verity پاسخ عادی می‌گیرد.
    # دستورهای مدیریتی مالک پیش از این بررسی اجرا می‌شوند.
    if chat_type in ("group", "supergroup"):
        lowered = normalize_text(text).lower()
        return any(word in lowered for word in TRIGGERS)

    # در گفت‌وگوی خصوصی به پیام‌ها پاسخ بده.
    return True


def handle_message(message):
    text = normalize_text(message.get("text") or message.get("caption") or "")
    if not text:
        return

    chat_id = get_chat_id(message)
    if chat_id is None:
        return

    owner = is_owner(message)
    message_id = message.get("message_id")

    if text.startswith("/") and owner:
        if handle_owner_command(chat_id, text):
            return

    # درخواست آیرون در گروه فقط همراه با صدا زدن نام Verity اجرا می‌شود.
    # در گفت‌وگوی خصوصی، خود درخواست آیرون به‌تنهایی کافی است.
    chat_type = get_chat_type(message)
    has_trigger = any(word in normalize_text(text).lower() for word in TRIGGERS)
    if asks_for_iron(text) and (chat_type not in ("group", "supergroup") or has_trigger):
        handle_iron_request(chat_id, message_id)
        return

    if not should_reply(message, text, owner):
        return

    answer = ask_ollama(message, text, owner=owner)
    try:
        send_message(chat_id, answer, reply_to=message_id)
    except Exception as exc:
        log.exception("Could not send message: %s", exc)


def poll():
    offset = int(DB.get("last_update_id", 0)) + 1
    log.info("Verity started. Owner ID: %s | model: %s", OWNER_ID, OLLAMA_MODEL)

    while True:
        try:
            updates = bale_call(
                "getUpdates",
                {"offset": offset, "timeout": POLL_TIMEOUT},
                timeout=POLL_TIMEOUT + 10,
            ) or []
            for update in updates:
                update_id = update.get("update_id")
                if update_id is not None:
                    offset = max(offset, int(update_id) + 1)
                    DB["last_update_id"] = int(update_id)
                message = update.get("message") or update.get("edited_message")
                if message:
                    try:
                        handle_message(message)
                    except Exception:
                        log.exception("Message handling failed")
                save_db()
        except KeyboardInterrupt:
            log.info("Verity stopped.")
            break
        except Exception as exc:
            log.exception("Polling error: %s", exc)
            time.sleep(4)


if __name__ == "__main__":
    if not BOT_TOKEN:
        raise SystemExit("ERROR: Set BOT_TOKEN in GitHub Secrets / environment.")
    poll()
