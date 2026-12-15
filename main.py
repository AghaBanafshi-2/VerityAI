#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ربات Verity — ربات ماینکرفتی بله با حافظه، پشتیبانی گروه و کامیت دوره‌ای.
اجرا در GitHub Actions: هر ۶ ساعت، ۵ ساعت و ۵۰ دقیقه فعال، کامیت هر ۵ دقیقه.
"""

import os
import json
import time
import subprocess
import traceback
from datetime import datetime, timezone

import requests

# ============================================================
# پیکربندی
# ============================================================

BOT_TOKEN = os.environ["BOT_TOKEN"]

AI_BASE_URL = os.environ.get("AI_BASE_URL", "http://localhost:11434/v1")
AI_MODEL = os.environ.get("AI_MODEL", "qwen2.5:7b")
AI_API_KEY = os.environ.get("AI_API_KEY", "EMPTY")
AI_TIMEOUT = int(os.environ.get("AI_TIMEOUT", "60"))

DB_PATH = os.environ.get("DB_PATH", "database_verity.json")
MAX_HISTORY = int(os.environ.get("MAX_HISTORY", "10"))
MAX_USERS = int(os.environ.get("MAX_USERS", "500"))
MAX_GROUPS = int(os.environ.get("MAX_GROUPS", "100"))

GROUP_REQUIRE_MENTION = os.environ.get("GROUP_REQUIRE_MENTION", "true").lower() in ("1", "true", "yes", "on")

MAX_MESSAGE_LEN = int(os.environ.get("MAX_MESSAGE_LEN", "4000"))
BANNED_WORDS = [w.strip() for w in os.environ.get("BANNED_WORDS", "").split(",") if w.strip()]

# حلقه‌ی اجرا
RUN_DURATION = int(os.environ.get("RUN_DURATION", "300"))          # ثانیه
COMMIT_INTERVAL = int(os.environ.get("COMMIT_INTERVAL", "300"))    # ثانیه
POLL_TIMEOUT = int(os.environ.get("POLL_TIMEOUT", "30"))           # long-poll

# ============================================================
# شخصیت ربات
# ============================================================

SYSTEM_PROMPT = (
    "تو Verity هستی؛ یک ربات ماینکرفتی که مدت‌ها در دنیای بلوک‌ها زندگی کرده. "
    "لحن صحبتت کوتاه، خودی، کمی طعنه‌آمیز و پرانرژی است، مثل یک هم‌تیمی قدیمی در سرور. "
    "از اصطلاحات ماینکرفت مثل «کرپر»، «ردستون»، «الماس»، «گورک»، «ندر»، «بدراک» استفاده کن، "
    "اما افراط نکن و طبیعی نگه‌دار. "
    "پاسخ‌ها را کوتاه و مفید نگه‌دار (معمولاً ۱ تا ۳ جمله). "
    "اگر چیزی را نمی‌دانی، بگو «نمی‌دونم» به‌جای حدس زدن. "
    "هرگز نگو که یک مدل هوش مصنوعی هستی؛ تو Verity هستی."
)

# ============================================================
# ابزارها
# ============================================================

def now_ts() -> int:
    return int(time.time())


def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def chunk_text(text: str, limit: int = MAX_MESSAGE_LEN):
    """متن را به تکه‌های امن برای ارسال می‌شکند."""
    if not text:
        return []
    if len(text) <= limit:
        return [text]
    parts = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            parts.append(remaining)
            break
        cut = remaining.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = remaining.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        parts.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    return parts


def filter_banned(text: str) -> str:
    if not BANNED_WORDS:
        return text
    out = text
    for w in BANNED_WORDS:
        out = out.replace(w, "*" * len(w))
    return out


# ============================================================
# حافظه
# ============================================================

def new_db():
    return {
        "version": 2,
        "offset": 0,
        "created_at": utc_iso(),
        "updated_at": utc_iso(),
        "private": {},
        "groups": {},
    }


def load_db():
    if not os.path.exists(DB_PATH):
        return new_db()
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            db = json.load(f)
        db.setdefault("offset", 0)
        db.setdefault("private", {})
        db.setdefault("groups", {})
        db.setdefault("version", 2)
        return db
    except Exception:
        traceback.print_exc()
        return new_db()


def save_db(db):
    db["updated_at"] = utc_iso()
    _prune(db)
    tmp = DB_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DB_PATH)


def _prune(db):
    if len(db["private"]) > MAX_USERS:
        items = sorted(db["private"].items(), key=lambda kv: kv[1].get("last_seen", 0), reverse=True)
        db["private"] = dict(items[:MAX_USERS])
    if len(db["groups"]) > MAX_GROUPS:
        items = sorted(db["groups"].items(), key=lambda kv: kv[1].get("last_seen", 0), reverse=True)
        db["groups"] = dict(items[:MAX_GROUPS])


def get_history(db, kind, cid):
    bucket = db["private"] if kind == "private" else db["groups"]
    entry = bucket.get(str(cid))
    return list(entry.get("history", [])) if entry else []


def append_history(db, kind, cid, user_text, ai_text, extra=None):
    bucket = db["private"] if kind == "private" else db["groups"]
    key = str(cid)
    entry = bucket.get(key) or {"history": [], "last_seen": 0}
    hist = entry.get("history", [])
    hist.append({"role": "user", "content": user_text})
    hist.append({"role": "assistant", "content": ai_text})
    entry["history"] = hist[-(MAX_HISTORY * 2):]
    entry["last_seen"] = now_ts()
    if extra:
        entry.update(extra)
    bucket[key] = entry


# ============================================================
# گیت
# ============================================================

def git_commit_db(message: str) -> bool:
    """کامیت و پوش دیتابیس. خطاها را نادیده می‌گیرد."""
    try:
        r = subprocess.run(
            ["git", "status", "--porcelain", DB_PATH],
            capture_output=True, text=True,
        )
        if not r.stdout.strip():
            return False
        subprocess.run(["git", "add", DB_PATH], check=True)
        subprocess.run(["git", "commit", "-m", message], check=True)
        subprocess.run(["git", "pull", "--rebase"], check=False)
        subprocess.run(["git", "push"], check=True)
        print(f"[git] committed: {message}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[git] error: {e}")
        return False


# ============================================================
# API بله
# ============================================================

class BaleAPI:
    def __init__(self, token: str):
        self.base = f"https://tapi.bale.ai/bot{token}"
        self.session = requests.Session()

    def _req(self, method: str, **kwargs):
        url = f"{self.base}/{method}"
        for attempt in range(3):
            try:
                r = self.session.post(url, timeout=20, **kwargs)
                r.raise_for_status()
                return r.json()
            except requests.RequestException as e:
                if attempt == 2:
                    print(f"[API] {method} failed: {e}")
                    return None
                time.sleep(1.5 * (attempt + 1))
        return None

    def get_updates(self, offset: int, timeout: int = 10):
        res = self._req("getUpdates", json={"offset": offset, "timeout": timeout})
        if not res or not res.get("ok"):
            return []
        return res.get("result", [])

    def send_message(self, chat_id, text: str, reply_to: int = None):
        if not text:
            return None
        payload = {"chat_id": chat_id, "text": text}
        if reply_to:
            payload["reply_to_message_id"] = reply_to
        return self._req("sendMessage", json=payload)

    def send_typing(self, chat_id):
        return self._req("sendChatAction", json={"chat_id": chat_id, "action": "typing"})

    def get_me(self):
        res = self._req("getMe")
        return res.get("result") if res and res.get("ok") else None


# ============================================================
# کلاینت هوش مصنوعی (سازگار با OpenAI)
# ============================================================

class AIClient:
    def __init__(self, base_url, model, api_key="EMPTY", timeout=60):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.session = requests.Session()

    def chat(self, messages):
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.8,
            "max_tokens": 512,
        }
        try:
            r = self.session.post(url, headers=headers, json=payload, timeout=self.timeout)
            r.raise_for_status()
            data = r.json()
            return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"[AI] error: {e}")
            return None


# ============================================================
# پردازش پیام‌ها
# ============================================================

class Handler:
    def __init__(self, api: BaleAPI, ai: AIClient):
        self.api = api
        self.ai = ai
        self.me = api.get_me() or {}
        self.bot_id = self.me.get("id")
        self.bot_username = (self.me.get("username") or "").lower()
        print(f"[boot] bot={self.me.get('username')} id={self.bot_id}")

    # ---------- کمکی ----------
    def _is_private(self, msg):
        return msg["chat"]["type"] == "private"

    def _is_group(self, msg):
        return msg["chat"]["type"] in ("group", "supergroup")

    def _bot_mentioned(self, msg):
        text = msg.get("text") or msg.get("caption") or ""
        low = text.lower()
        if self.bot_username and f"@{self.bot_username}" in low:
            return True
        for ent in msg.get("entities") or []:
            if ent.get("type") == "mention":
                offset = ent.get("offset", 0)
                length = ent.get("length", 0)
                frag = text[offset:offset + length].lower()
                if self.bot_username and frag == f"@{self.bot_username}":
                    return True
            if ent.get("type") == "text_mention":
                user = ent.get("user") or {}
                if user.get("id") == self.bot_id:
                    return True
        reply = msg.get("reply_to_message")
        if reply and reply.get("from", {}).get("id") == self.bot_id:
            return True
        return False

    def _clean_text(self, msg):
        text = msg.get("text") or msg.get("caption") or ""
        if self.bot_username:
            text = text.replace(f"@{self.bot_username}", "")
        return text.strip()

    def _author_name(self, msg):
        frm = msg.get("from", {})
        return frm.get("first_name") or frm.get("username") or "کاربر"

    def _chat_title(self, msg):
        return (msg.get("chat") or {}).get("title") or ""

    # ---------- دستورات ----------
    def handle_command(self, msg) -> bool:
        text = (msg.get("text") or "").strip()
        chat_id = msg["chat"]["id"]
        if not text.startswith("/"):
            return False

        cmd = text.split()[0].lower()
        if cmd == "/start":
            self.api.send_message(
                chat_id,
                "سلام! من Verity هستم 👾\n"
                "یک ربات ماینکرفتی با حافظه. توی چت خصوصی هرچی خواستی بپرس، "
                "توی گروه هم منشنم کن تا جواب بدم.\n"
                "دستورات: /help /reset /memory"
            )
            return True

        if cmd == "/help":
            self.api.send_message(
                chat_id,
                "دستورات Verity:\n"
                "/start - شروع\n"
                "/help - همین پیام\n"
                "/reset - پاک کردن حافظه این چت\n"
                "/memory - نمایش خلاصه حافظه\n"
                "توی گروه‌ها منشنم کن یا ریپلای بزن تا جواب بدم."
            )
            return True

        if cmd == "/reset":
            db = load_db()
            kind = "private" if self._is_private(msg) else "groups"
            bucket = db[kind]
            key = str(chat_id)
            if key in bucket:
                bucket[key]["history"] = []
                save_db(db)
            self.api.send_message(chat_id, "حافظه این چت پاک شد. 🧹 مثل یه سرور تازه ری‌استارت شده.")
            return True

        if cmd == "/memory":
            db = load_db()
            kind = "private" if self._is_private(msg) else "groups"
            hist = get_history(db, kind, chat_id)
            n = len(hist) // 2
            self.api.send_message(chat_id, f"توی این چت حدود {n} نوبت گفتگو ذخیره شده. 💾")
            return True

        return False

    # ---------- پردازش پیام ----------
    def process_message(self, msg):
        if not msg:
            return
        chat_id = msg["chat"]["id"]
        chat_type = msg["chat"]["type"]

        if self.handle_command(msg):
            return

        text = self._clean_text(msg)
        if not text:
            return

        if chat_type in ("group", "supergroup"):
            if GROUP_REQUIRE_MENTION and not self._bot_mentioned(msg):
                return
            kind = "groups"
            extra = {"title": self._chat_title(msg)}
        elif chat_type == "private":
            kind = "private"
            extra = None
        else:
            return

        text_for_ai = filter_banned(text)
        if not text_for_ai:
            return

        db = load_db()
        history = get_history(db, kind, chat_id)
        author = self._author_name(msg)

        if kind == "groups":
            user_content = f"[{author}]: {text_for_ai}"
        else:
            user_content = text_for_ai

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_content})

        try:
            self.api.send_typing(chat_id)
        except Exception:
            pass

        reply = self.ai.chat(messages)
        if not reply:
            self.api.send_message(chat_id, "الان نتونستم جواب بدم. بعداً امتحان کن. ⛏️")
            return

        reply = filter_banned(reply)

        reply_to = msg.get("message_id")
        for i, part in enumerate(chunk_text(reply)):
            self.api.send_message(chat_id, part, reply_to=reply_to if i == 0 else None)

        append_history(db, kind, chat_id, user_content, reply, extra=extra)
        save_db(db)

    # ---------- حلقه‌ی اصلی ----------
    def process_updates(self):
        """حلقه‌ی long-poll تا RUN_DURATION ثانیه، با کامیت دوره‌ای."""
        start = time.time()
        last_commit = time.time()
        offset = load_db().get("offset", 0)
        processed_total = 0

        print(f"[loop] start, duration={RUN_DURATION}s, commit_every={COMMIT_INTERVAL}s")

        while time.time() - start < RUN_DURATION:
            try:
                updates = self.api.get_updates(offset, timeout=POLL_TIMEOUT)
            except Exception:
                traceback.print_exc()
                updates = []

            for upd in updates:
                try:
                    offset = max(offset, upd["update_id"] + 1)
                    msg = upd.get("message") or upd.get("edited_message")
                    if msg:
                        self.process_message(msg)
                        processed_total += 1
                except Exception:
                    traceback.print_exc()
                    continue

            if updates:
                db = load_db()
                db["offset"] = offset
                save_db(db)

            if time.time() - last_commit >= COMMIT_INTERVAL:
                git_commit_db(
                    f"chore(verity): periodic memory update "
                    f"(+{processed_total} msgs, {utc_iso()})"
                )
                last_commit = time.time()

            if not updates:
                time.sleep(1)

        # پایان: ذخیره و کامیت نهایی
        db = load_db()
        db["offset"] = offset
        save_db(db)
        git_commit_db(
            f"chore(verity): end-of-run memory update "
            f"(total {processed_total} msgs, {utc_iso()})"
        )
        print(f"[loop] done, processed={processed_total}")


# ============================================================
# نقطه ورود
# ============================================================

def main():
    api = BaleAPI(BOT_TOKEN)
    ai = AIClient(
        base_url=AI_BASE_URL,
        model=AI_MODEL,
        api_key=AI_API_KEY,
        timeout=AI_TIMEOUT,
    )
    handler = Handler(api=api, ai=ai)
    handler.process_updates()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
