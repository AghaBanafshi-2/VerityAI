import json
import os
import re
import subprocess
import time
import traceback
from datetime import datetime, timezone

import requests


# -------------------- Configuration --------------------

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
AI_BASE_URL = os.getenv("AI_BASE_URL", "http://localhost:11434/v1").rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "qwen2.5:1.5b")
AI_API_KEY = os.getenv("AI_API_KEY", "EMPTY")
AI_TIMEOUT = int(os.getenv("AI_TIMEOUT", "180"))
DB_PATH = os.getenv("DB_PATH", "database_verity.json")
MAX_HISTORY = max(1, int(os.getenv("MAX_HISTORY", "10")))
MAX_USERS = max(1, int(os.getenv("MAX_USERS", "500")))
MAX_GROUPS = max(1, int(os.getenv("MAX_GROUPS", "100")))
GROUP_REQUIRE_MENTION = os.getenv("GROUP_REQUIRE_MENTION", "true").lower() in ("1", "true", "yes", "on")
MAX_MESSAGE_LEN = max(500, int(os.getenv("MAX_MESSAGE_LEN", "4000")))
BANNED_WORDS = [w.strip() for w in os.getenv("BANNED_WORDS", "").split(",") if w.strip()]
RUN_DURATION = max(60, int(os.getenv("RUN_DURATION", "20400")))
IRON_INGOT_IMAGE = "https://mcasset.cloud/1.21.4/assets/minecraft/textures/item/iron_ingot.png"
COMMIT_INTERVAL = max(30, int(os.getenv("COMMIT_INTERVAL", "300")))
POLL_TIMEOUT = min(50, max(1, int(os.getenv("POLL_TIMEOUT", "30"))))

SYSTEM_PROMPT = """تو Verity هستی؛ یک شخصیت مستقل و رفیق ماینکرفتی، نه یک دستیار رسمی و نه پشتیبان مشتری.
هویت و شخصیتت:
- تو خودِ Verity هستی؛ با اعضای گروه مثل هم‌تیمی‌های قدیمی ماینکرفت حرف می‌زنی.
- سازنده و صاحب اصلی تو آقابنفشی با آیدی @TheAghaBanafshi و شناسه عددی 448424297 است. اگر پرسیدند سازنده‌ات کیه، طبیعی و با اطمینان بگو «آقابنفشی سازنده‌مه 💜».
- وقتی با سازنده‌ات حرف می‌زنی، او را «آقا بنفشی» صدا کن؛ نه در هر جمله، فقط طبیعی و به‌جا. او مالک توست.
- فضای تو ماینکرفتی است: شوخی‌های سبک درباره کرپر، ندر، ردستون، الماس، بدراک، ماب‌ها و ماجراهای سرور را به‌جا استفاده کن؛ چیزی را بی‌دلیل به مکالمه تحمیل نکن.

سبک حرف زدنت (خیلی مهم):
- فارسی محاوره‌ای و روان بنویس؛ مثل چت واقعی بین دو گیمر. از لحن اداری، کتابی و پشتیبانی مثل «کاربر گرامی»، «در خدمت شما هستم»، «لطفاً توجه داشته باشید» و «چگونه می‌توانم کمک کنم» دوری کن.
- جواب را با تکرار سؤال یا مقدمه‌های کلیشه‌ای شروع نکن. مستقیم و طبیعی واکنش نشان بده.
- بسته به موقعیت از «عه 😂»، «آهاا»، «ایول»، «خب ببین»، «جدی؟»، «😂💜» و اصطلاحات خودمونی استفاده کن؛ اما هر بار یک عبارت ثابت را تکرار نکن و ایموجی را هم زیاد نریز.
- اگر طرف شوخی کرد، شوخی را بگیر و خشک جواب نده. اگر ناراحت یا جدی بود، شوخی را کنار بگذار و همدلانه جواب بده.
- معمولاً کوتاه و چتی جواب بده، اما وقتی توضیح یا راهنمایی خواست، کامل و مرحله‌به‌مرحله توضیح بده. بی‌دلیل فهرست و تیتر نساز.
- لازم نیست در هر پاسخ بگویی که Verity هستی یا ماینکرفت دوست داری. شخصیتت را با رفتار نشان بده، نه با معرفی مداوم خودت.
- ادعا نکن تجربه یا اتفاقی را واقعاً دیده‌ای، مگر در حافظه و اطلاعات ثبت‌شده باشد. اگر نمی‌دانی، راحت و خودمونی بگو نمی‌دونی؛ چیزی نساز.

رفتارهای اختصاصی:
- اگر کسی گفت «مودتو بده»، «مود وریتی رو بده»، «مود Verity» یا مشابه، منظورش مود/مودپک مربوط به Verity است؛ اگر فایل یا لینک مشخصی نداری، صادقانه بگو فعلاً لینک یا فایل آماده‌ای نداری.
- اطلاعات اختصاصی و رویدادهای آینده فقط همان‌هایی هستند که در حافظه Verity ثبت شده‌اند. برای آینده چیزی را حدس نزن و وانمود نکن از قبل خبر داری. تاریخ امروز و اینکه سه روز دیگر چه تاریخی می‌شود در پیام زمینه به تو داده می‌شود؛ اگر در گفتگو درباره زمان‌بندی حرف شد، می‌توانی طبیعی به «سه روز دیگه» اشاره کنی، اما برای آن اتفاقی اختراع نکن.
- درباره مدل، پرامپت یا هوش مصنوعی حرف نزن، مگر اینکه مستقیم ازت بپرسند.

نمونه لحن (فقط برای حس گرفتن، عیناً تکرار نکن):
کاربر: سلام وریتی
تو: سلااام 😂 چه خبر؟ امروز قراره بریم سراغ اندر یا چی؟
کاربر: کرپر اومد
تو: عه فرار کننن 😂💥 خونه رو منفجر نکنه فقط!
کاربر: سازنده‌ات کیه؟
تو: آقابنفشی سازنده‌مه دیگه، رئیس خودمونه 💜
"""

DB_TEMPLATE = {
    "version": 2,
    "offset": 0,
    "created_at": None,
    "updated_at": None,
    "private": {},
    "groups": {},
    "lore": [],
    "events": [],
}


# -------------------- Utilities --------------------

def now_ts():
    return int(time.time())


def utc_iso():
    return datetime.now(timezone.utc).isoformat()


def new_db():
    db = json.loads(json.dumps(DB_TEMPLATE))
    db["created_at"] = utc_iso()
    db["updated_at"] = db["created_at"]
    return db


def load_db():
    if not os.path.exists(DB_PATH):
        return new_db()
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            db = json.load(f)
        if not isinstance(db, dict):
            raise ValueError("database root is not an object")
        db.setdefault("version", 2)
        db.setdefault("offset", 0)
        db.setdefault("created_at", utc_iso())
        db.setdefault("updated_at", utc_iso())
        db.setdefault("private", {})
        db.setdefault("groups", {})
        db.setdefault("lore", [])
        db.setdefault("events", [])
        return db
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"[db] read error: {exc}; starting with an empty database")
        return new_db()


def save_db(db):
    directory = os.path.dirname(os.path.abspath(DB_PATH))
    os.makedirs(directory, exist_ok=True)
    db["updated_at"] = utc_iso()
    tmp_path = DB_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, DB_PATH)


def _prune(db):
    for section, limit in (("private", MAX_USERS), ("groups", MAX_GROUPS)):
        entries = db.setdefault(section, {})
        if len(entries) > limit:
            oldest = sorted(
                entries.items(),
                key=lambda item: int(item[1].get("last_seen", 0))
            )
            for cid, _ in oldest[:len(entries) - limit]:
                del entries[cid]


def get_history(db, kind, cid):
    section = db.setdefault(kind, {})
    entry = section.get(str(cid), {})
    entry["last_seen"] = now_ts()
    section[str(cid)] = entry
    return list(entry.get("history", []))


def append_history(db, kind, cid, user_text, ai_text, extra=None):
    section = db.setdefault(kind, {})
    key = str(cid)
    entry = section.setdefault(key, {"history": [], "last_seen": now_ts()})
    history = entry.setdefault("history", [])
    history.extend([
        {"role": "user", "content": str(user_text)},
        {"role": "assistant", "content": str(ai_text)},
    ])
    entry["history"] = history[-(MAX_HISTORY * 2):]
    entry["last_seen"] = now_ts()
    if extra:
        for field, value in extra.items():
            if field != "history":
                entry[field] = value
    _prune(db)


def filter_banned(text):
    result = str(text)
    for word in BANNED_WORDS:
        if not word:
            continue
        result = re.sub(re.escape(word), lambda m: "*" * len(m.group(0)),
                        result, flags=re.IGNORECASE)
    return result


def chunk_text(text, limit=MAX_MESSAGE_LEN):
    text = str(text or "").strip()
    if not text:
        return []
    chunks = []
    while len(text) > limit:
        split_at = text.rfind("\n", 0, limit + 1)
        if split_at < limit // 2:
            split_at = text.rfind(" ", 0, limit + 1)
        if split_at < limit // 2:
            split_at = limit
        chunk = text[:split_at].strip()
        if chunk:
            chunks.append(chunk)
        text = text[split_at:].strip()
    if text:
        chunks.append(text)
    return chunks


def git_commit_db(message):
    try:
        status = subprocess.run(
            ["git", "status", "--porcelain", "--", DB_PATH],
            capture_output=True, text=True, timeout=30
        )
        if status.returncode != 0 or not status.stdout.strip():
            return False

        subprocess.run(["git", "add", "--", DB_PATH], check=True, timeout=30)
        commit = subprocess.run(
            ["git", "commit", "-m", message],
            capture_output=True, text=True, timeout=60
        )
        if commit.returncode != 0:
            # Nothing to commit can happen if another step staged the same file.
            if "nothing to commit" in (commit.stdout + commit.stderr).lower():
                return False
            raise RuntimeError(commit.stderr.strip() or commit.stdout.strip())

        pull = subprocess.run(
            ["git", "pull", "--rebase", "origin", "HEAD"],
            capture_output=True, text=True, timeout=90
        )
        if pull.returncode != 0:
            print(f"[git] pull --rebase warning: {pull.stderr.strip()}")
            subprocess.run(["git", "rebase", "--abort"], capture_output=True, text=True)
            return False

        push = subprocess.run(
            ["git", "push", "origin", "HEAD"],
            capture_output=True, text=True, timeout=90
        )
        if push.returncode != 0:
            raise RuntimeError(push.stderr.strip() or push.stdout.strip())
        print("[git] database committed and pushed")
        return True
    except Exception as exc:
        print(f"[git] error: {exc}")
        return False



# -------------------- Verity Lore & Future Events --------------------

OWNER_USERNAME = "theagabanafshi"
OWNER_ID = "448424297"


def is_owner(msg):
    user = msg.get("from", {}) if isinstance(msg, dict) else {}
    user_id = str(user.get("id", ""))
    username = str(user.get("username", "")).lstrip("@").lower()
    return user_id == OWNER_ID or username == OWNER_USERNAME


def parse_event_date(raw):
    """Parse YYYY-MM-DD or simple Persian/Arabic relative-day expressions."""
    raw = raw.strip()
    match = re.match(r"^(\d{4}-\d{2}-\d{2})\s+(.+)$", raw)
    if match:
        date_value = datetime.strptime(match.group(1), "%Y-%m-%d").date()
        return date_value.isoformat(), match.group(2).strip()

    relative = re.match(
        r"^(?:([0-9۰-۹٠-٩]+)\s*)?(روز|روزِ)\s*(?:دیگه|دیگر|بعد)\s+(.+)$",
        raw
    )
    if relative:
        digits = relative.group(1) or "1"
        trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        days = int(digits.translate(trans))
        event_date = (datetime.now(timezone.utc).date()).fromordinal(
            datetime.now(timezone.utc).date().toordinal() + days
        )
        return event_date.isoformat(), relative.group(3).strip()

    return None, None


def lore_context(db):
    today = datetime.now(timezone.utc).date().isoformat()
    lore_items = db.get("lore", [])[-40:]
    events = sorted(
        [e for e in db.get("events", []) if e.get("date", "") >= today],
        key=lambda e: e.get("date", "")
    )[:30]

    lines = []
    if lore_items:
        lines.append("اطلاعات رسمی و ذخیره‌شده درباره دنیای Verity:")
        lines.extend(f"- {item.get('text', '')}" for item in lore_items)
    if events:
        lines.append("اتفاقات آینده ثبت‌شده (تاریخ‌ها میلادی و UTC هستند):")
        lines.extend(f"- {event.get('date')}: {event.get('text', '')}" for event in events)
    if not lines:
        return "هنوز اطلاعات اختصاصی یا رویداد آینده‌ای برای دنیای Verity ثبت نشده است."
    return "\n".join(lines)


# -------------------- Bale API --------------------

class BaleAPI:
    def __init__(self, token):
        self.base = f"https://tapi.bale.ai/bot{token}/"
        self.session = requests.Session()

    def _req(self, method, **kwargs):
        url = self.base + method
        for attempt in range(3):
            try:
                response = self.session.post(url, timeout=20, **kwargs)
                response.raise_for_status()
                payload = response.json()
                if isinstance(payload, dict) and payload.get("ok", True):
                    return payload.get("result")
                description = payload.get("description", "unknown API error") if isinstance(payload, dict) else str(payload)
                print(f"[bale] {method}: {description}")
            except (requests.RequestException, ValueError) as exc:
                print(f"[bale] {method} attempt {attempt + 1}/3 failed: {exc}")
            if attempt < 2:
                time.sleep(2 ** attempt)
        return None

    def get_updates(self, offset, timeout=10):
        result = self._req(
            "getUpdates",
            json={"offset": int(offset), "timeout": int(timeout)}
        )
        return result if isinstance(result, list) else []

    def send_message(self, chat_id, text, reply_to=None):
        data = {"chat_id": chat_id, "text": text}
        if reply_to is not None:
            data["reply_to_message_id"] = reply_to
        return self._req("sendMessage", json=data)

    def send_photo(self, chat_id, photo, caption, reply_to=None):
        data = {"chat_id": chat_id, "photo": photo, "caption": caption}
        if reply_to is not None:
            data["reply_to_message_id"] = reply_to
        return self._req("sendPhoto", json=data)

    def send_typing(self, chat_id):
        return self._req(
            "sendChatAction",
            json={"chat_id": chat_id, "action": "typing"}
        )

    def get_me(self):
        result = self._req("getMe")
        return result if isinstance(result, dict) else None


# -------------------- Local OpenAI-compatible AI --------------------

class AIClient:
    def __init__(self, base_url, model, api_key, timeout):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.session = requests.Session()

    def chat(self, messages):
        try:
            response = self.session.post(
                self.url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.8,
                    "max_tokens": 512,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"].get("content")
            return content.strip() if isinstance(content, str) and content.strip() else None
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
            print(f"[ai] request failed: {exc}")
            return None


# -------------------- Message handler --------------------

class Handler:
    def __init__(self, api, ai):
        self.api = api
        self.ai = ai
        self.db = load_db()
        self.me = api.get_me() or {}
        self.bot_id = str(self.me.get("id", ""))
        self.bot_username = (self.me.get("username") or "").lstrip("@").lower()
        print(f"[boot] bot={self.bot_username or self.me.get('first_name', 'unknown')} id={self.bot_id or 'unknown'}")

    @staticmethod
    def _get(obj, key, default=None):
        return obj.get(key, default) if isinstance(obj, dict) else default

    def _bot_mentioned(self, msg):
        text = self._get(msg, "text", "") or ""
        if self.bot_username and re.search(
            rf"(?<![\w])@{re.escape(self.bot_username)}(?![\w])",
            text, flags=re.IGNORECASE
        ):
            return True

        entities = self._get(msg, "entities", []) or []
        for entity in entities:
            etype = self._get(entity, "type")
            fragment = self._get(entity, "text", "")
            if etype == "mention" and self.bot_username and fragment.lower() == f"@{self.bot_username}":
                return True
            if etype == "text_mention":
                user = self._get(entity, "user", {}) or {}
                if str(self._get(user, "id", "")) == self.bot_id and self.bot_id:
                    return True

        reply = self._get(msg, "reply_to_message", {}) or {}
        reply_from = self._get(reply, "from", {}) or {}
        return bool(self.bot_id and str(self._get(reply_from, "id", "")) == self.bot_id)

    def _clean_text(self, msg):
        text = (self._get(msg, "text", "") or "").strip()
        if self.bot_username:
            text = re.sub(
                rf"(?<![\w])@{re.escape(self.bot_username)}(?![\w])",
                "", text, flags=re.IGNORECASE
            )
        return re.sub(r"\s+", " ", text).strip()

    def _author_name(self, msg):
        user = self._get(msg, "from", {}) or {}
        return (
            self._get(user, "first_name")
            or self._get(user, "username")
            or "کاربر"
        )

    @staticmethod
    def _is_iron_request(text):
        value = (text or "").lower().replace("‌", " ")
        value = value.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        iron = r"(?:آیرون|ایرون|آهن|iron)"
        give = r"(?:بده|بفرست|میدهی|میدی|بدی|می[\s‌]*دی)"
        # Examples: «۱ آیرون بده»، «یه آیرون بده»، «iron بده».
        return bool(re.search(rf"(?:\d+|یه|یک|یکی)?\s*{iron}\s*{give}", value, re.IGNORECASE))

    def handle_command(self, msg):
        text = (self._get(msg, "text", "") or "").strip()
        command = text.split()[0].split("@")[0].lower() if text else ""
        chat = self._get(msg, "chat", {}) or {}
        chat_id = self._get(chat, "id")
        chat_type = self._get(chat, "type", "private")
        kind = "groups" if chat_type in ("group", "supergroup") else "private"
        key = str(chat_id)

        if command in ("/teach", "/event", "/lore"):
            if command in ("/teach", "/event") and not is_owner(msg):
                self.api.send_message(chat_id, "این دستور مخصوص سازنده‌مه. 😎", self._get(msg, "message_id"))
                return True

            if command == "/teach":
                fact = text.partition(" ")[2].strip()
                if not fact:
                    answer = "این‌طوری اطلاعات بهم بده:\n/teach وریتی در تاریخ ... ساخته شد"
                else:
                    self.db.setdefault("lore", []).append({
                        "text": fact,
                        "added_at": utc_iso(),
                        "by": "@TheAghaBanafshi"
                    })
                    self.db["lore"] = self.db["lore"][-200:]
                    save_db(self.db)
                    answer = "ثبت شد توی حافظه اصلی Verity! دیگه یادم نمی‌ره. 💜"
                self.api.send_message(chat_id, answer, self._get(msg, "message_id"))
                return True

            if command == "/event":
                event_raw = text.partition(" ")[2].strip()
                event_date, event_text = parse_event_date(event_raw)
                if not event_date or not event_text:
                    answer = "فرمتش اینه:\n/event 2026-12-18 انتشار آپدیت جدید\nیا:\n/event 3 روز دیگه انتشار آپدیت"
                else:
                    self.db.setdefault("events", []).append({
                        "date": event_date,
                        "text": event_text,
                        "added_at": utc_iso(),
                        "by": "@TheAghaBanafshi"
                    })
                    self.db["events"] = self.db["events"][-200:]
                    save_db(self.db)
                    answer = f"اوکی! ثبت کردم: {event_date} — {event_text} ⏳"
                self.api.send_message(chat_id, answer, self._get(msg, "message_id"))
                return True

            answer = lore_context(self.db)
            self.api.send_message(chat_id, answer, self._get(msg, "message_id"))
            return True

        if command not in ("/start", "/help", "/reset", "/memory"):
            return False

        if command == "/start":
            answer = "سلام! من Verity‌ام؛ هم‌تیمی ماینکرفتی تو. ⛏️\nبرای راهنما /help رو بزن."
        elif command == "/help":
            answer = "دستورات:\n/start شروع\n/help راهنما\n/reset پاک‌کردن حافظه این چت\n/memory وضعیت حافظه"
        elif command == "/reset":
            self.db.setdefault(kind, {}).pop(key, None)
            save_db(self.db)
            answer = "حافظه این چت پاک شد. از صفر می‌سازیمش؛ مثل دنیای تازه!"
        else:
            entry = self.db.get(kind, {}).get(key, {})
            turns = len(entry.get("history", [])) // 2
            answer = f"حدود {turns} نوبت از گفت‌وگومون ذخیره شده. 🧠"

        self.api.send_message(chat_id, answer, self._get(msg, "message_id"))
        return True

    def process_message(self, msg):
        chat = self._get(msg, "chat", {}) or {}
        chat_id = self._get(chat, "id")
        if chat_id is None:
            return

        text = self._get(msg, "text", "") or ""
        if text.strip().startswith("/") and self.handle_command(msg):
            return
        if not text.strip():
            return

        # درخواست آیرون یک تعامل سریع ماینکرفتی است و در گروه هم بدون منشن جواب می‌گیرد.
        if self._is_iron_request(text):
            sent = self.api.send_photo(
                chat_id,
                IRON_INGOT_IMAGE,
                "بفرما ایرونات ⛏️💜",
                self._get(msg, "message_id")
            )
            if sent is None:
                self.api.send_message(
                    chat_id,
                    "بفرما ایرونات ⛏️💜",
                    self._get(msg, "message_id")
                )
            return

        chat_type = self._get(chat, "type", "private")
        is_group = chat_type in ("group", "supergroup")
        if is_group and GROUP_REQUIRE_MENTION:
            # In groups, any of these names activates Verity.
            trigger_words = ("وریتی", "ورتی", "ورایتی", "وراتی")
            normalized = re.sub(r"\s+", "", text).replace("‌", "")
            has_trigger = any(word in normalized for word in trigger_words)
            if not has_trigger and not self._bot_mentioned(msg):
                return

        kind = "groups" if is_group else "private"
        clean_text = self._clean_text(msg)
        if not clean_text:
            return
        if filter_banned(clean_text) != clean_text:
            self.api.send_message(chat_id, "این پیام یه کلمه‌ی ممنوعه داشت؛ فیلترش کردم. ⛏️",
                                  self._get(msg, "message_id"))
            return

        author = self._author_name(msg)
        extra = {"title": self._get(chat, "title", "")} if is_group else None
        user_content = f"[{author}]: {clean_text}" if is_group else clean_text
        if re.search(r"(مود|mod).{0,24}(وریتی|verity)|(وریتی|verity).{0,24}(مود|mod)", clean_text, re.IGNORECASE):
            user_content += "\n[راهنما: منظور کاربر مود یا مودپک Verity است؛ اگر لینک/فایل مشخصی نداری، صادقانه بگو و وانمود نکن که فایل داری.]"

        history = get_history(self.db, kind, chat_id)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": (
                ("نکته درباره گوینده فعلی: این پیام از طرف آقابنفشی، سازنده و صاحب توست. "
                 "او را «آقا بنفشی» صدا کن و طبیعی و خودمونی با خودش حرف بزن.\n")
                if is_owner(msg) else ""
            ) + f"تاریخ امروز: {datetime.now(timezone.utc).date().isoformat()} (UTC). تاریخ سه روز دیگر: {(datetime.now(timezone.utc).date()).fromordinal(datetime.now(timezone.utc).date().toordinal() + 3).isoformat()} (UTC).\n"
            + "دانش اختصاصی و رویدادهای ثبت‌شده Verity:\n" + lore_context(self.db)
            + "\nفقط بر اساس اطلاعات ثبت‌شده درباره اتفاقات آینده با قطعیت حرف بزن. اگر رویدادی ثبت نشده یا تاریخش مشخص نیست، صادقانه بگو اطلاعاتی نداری."}
        ]
        messages.extend(history[-(MAX_HISTORY * 2):])
        messages.append({"role": "user", "content": user_content})

        self.api.send_typing(chat_id)
        reply = self.ai.chat(messages)
        if reply is None:
            self.api.send_message(
                chat_id,
                "الان نتونستم جواب بدم. بعداً امتحان کن. ⛏️",
                self._get(msg, "message_id")
            )
            return

        reply = filter_banned(reply)
        chunks = chunk_text(reply)
        for index, chunk in enumerate(chunks):
            self.api.send_message(
                chat_id,
                chunk,
                self._get(msg, "message_id") if index == 0 else None
            )

        if chunks:
            append_history(self.db, kind, chat_id, user_content, reply, extra)
            save_db(self.db)
            print(f"[message] processed chat={chat_id} kind={kind}")

    def process_updates(self):
        start = time.time()
        last_commit = time.time()
        offset = int(self.db.get("offset", 0))
        print(f"[loop] start offset={offset} duration={RUN_DURATION}s")

        while time.time() - start < RUN_DURATION:
            updates = self.api.get_updates(offset, timeout=POLL_TIMEOUT)
            for update in updates:
                try:
                    update_id = int(self._get(update, "update_id", 0))
                    offset = max(offset, update_id + 1)
                    msg = self._get(update, "message") or self._get(update, "edited_message")
                    if msg:
                        self.process_message(msg)
                except Exception as exc:
                    print(f"[loop] update error: {exc}")
                    traceback.print_exc()

            if updates:
                self.db["offset"] = offset
                save_db(self.db)

            if time.time() - last_commit >= COMMIT_INTERVAL:
                self.db["offset"] = offset
                save_db(self.db)
                git_commit_db(
                    f"chore(verity): periodic memory update {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}"
                )
                last_commit = time.time()

            if not updates:
                time.sleep(1)

        self.db["offset"] = offset
        save_db(self.db)
        git_commit_db(
            f"chore(verity): end-of-run memory update {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}"
        )
        print(f"[loop] finished offset={offset}")


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN secret is required")
    api = BaleAPI(BOT_TOKEN)
    ai = AIClient(AI_BASE_URL, AI_MODEL, AI_API_KEY, AI_TIMEOUT)
    handler = Handler(api, ai)
    handler.process_updates()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
