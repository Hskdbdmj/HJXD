import os
import asyncio
import requests
import fitz  # PyMuPDF
import logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

# ---------- Config ----------
TOKEN = os.getenv("BOT_TOKEN")  # must be set in Render environment variables
DEVELOPER_NAME = "نهاد خالد"
HAND_BRAKE_SECONDS = float(os.getenv("HAND_BRAKE_SECONDS", "0.8"))  # delay to avoid rate limits / resource spikes
TMP_DIR = "/tmp"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------- Books (official) ----------
BOOKS = {
    "اللغة العربيه الجزء الاول": {"pages": 136},
    "اللغة العربيه الجزء الثاني": {"pages": 136},
    "الرياضيات": {"pages": 196},
    "الاجتماعيات": {"pages": 140},
    "علم الاحياء": {"pages": 92},
    "الكيمياء": {"pages": 96},
    "الفيزياء": {"pages": 88},
    "اللغة الانكليزية(للكراس)": {"pages": 127},
    "اللغة الانكليزيه(الملون)": {"pages": 120},
    "الحاسوب": {"pages": 144},
    "التربيه الاسلاميه": {"pages": 120},
}

# ---------- Notes (malaazem) - 'ملزمة الحاسوب' removed on request ----------
NOTES = {
    "ملزمه اسلاميه ثانى متوسط": {"pages": 68},
    "ملزمة العربي الجزء الاول": {"pages": 78},
    "ملزمة العربي الجزء الثاني": {"pages": 83},
    "ملزمة اللغة الانكليزية": {"pages": 128},
    "ملزمة الرياضيات": {"pages": 159},
    "ملزمة الكيمياء": {"pages": 59},
    "ملزمة الفيزياء": {"pages": 104},
    "ملزمة الاجتماعيات": {"pages": 68},
}

# ---------- PDF URLs (books + notes) ----------
PDF_URLS = {
    # books (official)
    "اللغة العربيه الجزء الاول": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20العربي%20الثاني%20المتوسط%20الجزء%20الاول.pdf",
    "اللغة العربيه الجزء الثاني": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20العربي%20الثاني%20المتوسط%20الجزء%20الثاني.pdf",
    "الرياضيات": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20الرياضيات%20الثاني%20المتوسط.pdf",
    "الاجتماعيات": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20الاجتماعيات%20الثاني%20المتوسط.pdf",
    "علم الاحياء": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20الاحياء%20الثاني%20المتوسط.pdf",
    "الكيمياء": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20الكيمياء%20الثاني%20المتوسط.pdf",
    "الفيزياء": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20الفيزياء%20الثاني%20المتوسط.pdf",
    "اللغة الانكليزية(للكراس)": "https://bk2.shr4.com/books/bb2/2023-2024/كتاب%20الانكليزي%20النشاط%20الثاني%20المتوسط.pdf",
    "اللغة الانكليزيه(الملون)": "https://bk2.shr4.com/books/bb2/2023-2024/كتاب%20الانكليزي%20الطالب%20الثاني%20المتوسط.pdf",
    "الحاسوب": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20الحاسوب%20الثاني%20المتوسط.pdf",
    "التربيه الاسلاميه": "https://bk2.shr4.com/books/bb2/2024-2025/كتاب%20الاسلامية%20الثاني%20المتوسط.pdf",

    # notes (malaazem)
    "ملزمه اسلاميه ثانى متوسط": "https://m8.shr4.com/m8/%D8%A7%D8%B3%D9%84%D8%A7%D9%85%D9%8A%D8%A9/%D9%85%D9%84%D8%B2%D9%85%D8%A9%20%D8%A7%D8%B3%D9%84%D8%A7%D9%85%D9%8A%D8%A9%20%D8%AB%D8%A7%D9%86%D9%8A%20%D9%85%D8%AA%D9%88%D8%B3%D8%B7.pdf",
    "ملزمة العربي الجزء الاول": "https://m8.shr4.com/m8/%d8%b9%d8%b1%d8%a8%d9%8a/%d9%85%d9%84%d8%b2%d9%85%d8%a9%20%d8%a7%d9%84%d8%b9%d8%b1%d8%a8%d9%8a%20%d8%a7%d9%84%d8%ab%d8%a7%d9%86%d9%8a%20%d9%85%d8%aa%d9%88%d8%b3%d8%b7%20%d8%a7%d9%84%d8%ac%d8%b2%d8%a1%20%d8%a7%d9%84%d8%a7%d9%88%d9%84.pdf",
    "ملزمة العربي الجزء الثاني": "https://m8.shr4.com/m8/%D8%B9%D8%B1%D8%A8%D9%8A/%D9%85%D9%84%D8%B2%D9%85%D8%A9%20%D8%A7%D9%84%D8%B9%D8%B1%D8%A8%D9%8A%20%D8%A7%D9%84%D8%AB%D8%A7%D9%86%D9%8A%20%D9%85%D9%88%D8%B3%D8%B7%20%D8%A7%D9%84%D8%AC%D8%B2%D8%A1%20%D8%A7%D9%84%D8%AB%D8%A7%D9%86%D9%8A.pdf",
    "ملزمة اللغة الانكليزية": "https://m8.shr4.com/m8/%D8%A7%D9%86%D9%83%D9%84%D9%8A%D8%B2%D9%8A/%D9%85%D9%84%D8%B2%D9%85%D8%A9%20%D8%A7%D9%86%D9%83%D9%84%D9%8A%D8%B2%D9%8A%20%D8%A7%D9%84%D8%AB%D8%A7%D9%86%D9%8A%20%D9%85%D8%AA%D9%88%D8%B3%D8%B7%20%D8%A7%D9%84%D8%A7%D8%B3%D8%AA%D8%A7%D8%B0%20%D8%B9%D9%84%D9%8A%20%D9%8A%D8%AD%D9%8A%D9%89.pdf",
    "ملزمة الرياضيات": "https://m8.shr4.com/m8/%D8%B1%D9%8A%D8%A7%D8%B6%D9%8A%D8%A7%D8%AA/%D9%85%D9%84%D8%B2%D9%85%D8%A9%20%D8%B1%D9%8A%D8%A7%D8%B6%D9%8A%D8%A7%D8%AA%20%D8%AB%D8%A7%D9%86%D9%8A%20%D9%85%D8%AA%D9%88%D8%B3%D8%B7.pdf",
    "ملزمة الكيمياء": "https://m8.shr4.com/m8/%D8%A7%D9%84%D9%83%D9%8A%D9%85%D9%8A%D8%A7%D8%A1/%D9%85%D9%84%D8%B2%D9%85%D8%A9%20%D9%83%D9%8A%D9%85%D9%8A%D8%A7%D8%A1%20%D8%AB%D8%A7%D9%86%D9%8A%20%D9%85%D8%AA%D9%88%D8%B3%D8%B7.pdf",
    "ملزمة الفيزياء": "https://m8.shr4.com/m8/%D8%A7%D9%84%D9%83%D9%8A%D9%85%D9%8A%D8%A7%D8%A1/%D9%85%D9%84%D8%B2%D9%85%D8%A9%20%D9%83%D9%8A%D9%85%D9%8A%D8%A7%D8%A1%20%D8%AB%D8%A7%D9%86%D9%8A%20%D9%85%D8%AA%D9%88%D8%B3%D8%B7.pdf",
    "ملزمة الاجتماعيات": "https://m8.shr4.com/m8/%D8%A7%D8%AC%D8%AA%D9%85%D8%A7%D8%B9%D9%8A%D8%A7%D8%AA/%D9%85%D9%84%D8%B2%D9%85%D8%A9%20%D8%A7%D8%AC%D8%AA%D9%85%D8%A7%D8%B9%D9%8A%D8%A7%D8%AA%20%D8%AB%D8%A7%D9%86%D9%8A%20%D9%85%D8%AA%D9%88%D8%B3%D8%B7%20%D8%A7%D9%84%D8%A7%D8%B3%D8%AA%D8%A7%D8%B0%20%D9%85%D9%88%D8%B3%D9%89%20%D8%AC%D8%B9%D9%81%D8%B1.pdf",
}

# ---------- Utilities ----------
def safe_filename(name: str) -> str:
    # keep simple ASCII-safe filename
    return "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name)

async def download_pdf(url: str, dest: str, timeout=30):
    # simple safe downloader with stream and checks
    try:
        resp = requests.get(url, stream=True, timeout=timeout)
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(1024*8):
                if chunk:
                    f.write(chunk)
        return True, None
    except Exception as e:
        return False, str(e)

async def render_page_to_image(pdf_path: str, page_no: int, out_image: str):
    try:
        doc = fitz.open(pdf_path)
        if page_no < 1 or page_no > doc.page_count:
            doc.close()
            return False, f"صفحة خارج النطاق (1..{doc.page_count})"
        pix = doc[page_no-1].get_pixmap(matrix=fitz.Matrix(2,2))
        pix.save(out_image)
        doc.close()
        return True, None
    except Exception as e:
        return False, str(e)

def build_main_menu():
    keyboard = [
        [InlineKeyboardButton("📚 كتب", callback_data="category:books"),
         InlineKeyboardButton("📝 ملازم", callback_data="category:notes")],
    ]
    return InlineKeyboardMarkup(keyboard)

def build_subject_keyboard(category="books"):
    if category == "books":
        items = list(BOOKS.keys())
        prefix = "book:"
    else:
        items = list(NOTES.keys())
        prefix = "note:"
    buttons = [InlineKeyboardButton(name, callback_data=prefix + name) for name in items]
    keyboard = [buttons[i:i+3] for i in range(0, len(buttons), 3)]
    keyboard.append([InlineKeyboardButton("↩️ رجوع", callback_data="category:main")])
    return InlineKeyboardMarkup(keyboard)

def build_nav_keyboard(subject: str, page: int, total_pages: int):
    buttons = []
    if page > 1:
        buttons.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"nav:{subject}:{page-1}"))
    buttons.append(InlineKeyboardButton(f"الصفحة {page}/{total_pages}", callback_data="noop"))
    if page < total_pages:
        buttons.append(InlineKeyboardButton("➡️ التالي", callback_data=f"nav:{subject}:{page+1}"))
    # add small back to menu
    buttons.append(InlineKeyboardButton("↩️ للقائمة", callback_data="category:main"))
    # layout: two rows (nav row, back row)
    return InlineKeyboardMarkup([buttons[:3], buttons[3:4]])

# ---------- Handlers ----------
async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Accept both /start and "بوت"
    try:
        if update.message:
            await update.message.reply_text("🔰 مرحباً! اكتب 'بوت' لفتح القائمة أو استخدم /start", reply_markup=build_main_menu())
    except Exception as e:
        logger.exception("start_handler")

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    if data == "category:books":
        await query.edit_message_text("📚 اختر كتابًا:", reply_markup=build_subject_keyboard("books"))
        return
    if data == "category:notes":
        await query.edit_message_text("📝 اختر ملزمة:", reply_markup=build_subject_keyboard("notes"))
        return
    if data == "category:main":
        await query.edit_message_text("🔰 اختر نوع المحتوى:", reply_markup=build_main_menu())
        return
    if data == "noop":
        return  # do nothing for informational button
    if data.startswith("book:") or data.startswith("note:"):
        kind, subject = data.split(":", 1)
        context.user_data["subject"] = subject
        context.user_data["subject_type"] = "book" if kind == "book" else "note"
        await query.edit_message_text(f"📖 اخترت: {subject}\\n✍️ أرسل رقم الصفحة (Reply على هذه الرسالة):")
        return
    if data.startswith("nav:"):
        try:
            _, subject, page_str = data.split(":", 2)
            page = int(page_str)
        except Exception:
            await query.edit_message_text("⚠️ خطأ في بيانات التنقل")
            return
        total_pages = BOOKS.get(subject, {}).get("pages") if subject in BOOKS else NOTES.get(subject, {}).get("pages")
        # fetch and send page
        await send_page_by_subject(update.effective_chat.id, subject, page, context)
        return

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        text = update.message.text.strip()
        # open menu when user sends "بوت" or "/start"
        if text == "بوت" or text == "/start":
            await update.message.reply_text("🔰 اختر نوع المحتوى:", reply_markup=build_main_menu())
            return
        # require reply to bot's prompt
        if not update.message.reply_to_message:
            return
        if "subject" not in context.user_data:
            return
        if not text.isdigit():
            await update.message.reply_text("✍️ أرسل رقم الصفحة بالارقام فقط.")
            return
        subject = context.user_data["subject"]
        subject_type = context.user_data.get("subject_type", "book")
        page = int(text)
        total_pages = BOOKS.get(subject, {}).get("pages") if subject_type == "book" else NOTES.get(subject, {}).get("pages")
        if total_pages is None:
            await update.message.reply_text("⚠️ هذا الكتاب/الملزمة غير موجود.")
            return
        if page < 1 or page > total_pages:
            await update.message.reply_text(f"⚠️ الصفحة غير موجودة! عدد صفحات '{subject}' هو {total_pages}.")
            return
        await send_page_by_subject(update.effective_chat.id, subject, page, context)
    except Exception as e:
        logger.exception("handle_message error")
        try:
            await update.message.reply_text("⚠️ حدث خطأ. حاول مرة ثانية.")
        except: pass

# ---------- Core: fetch PDF, render page, send photo ----------
async def send_page_by_subject(chat_id: int, subject: str, page: int, context: ContextTypes.DEFAULT_TYPE):
    try:
        await asyncio.sleep(HAND_BRAKE_SECONDS)  # handbrake to reduce spikes
        pdf_url = PDF_URLS.get(subject)
        if not pdf_url:
            await context.bot.send_message(chat_id, "⚠️ لا يوجد رابط لهذا الكتاب/الملزمة.")
            return
        safe_name = safe_filename(subject)
        pdf_path = os.path.join(TMP_DIR, f"{safe_name}.pdf")
        image_path = os.path.join(TMP_DIR, f"{safe_name}_p{page}.png")
        # download if not exists or page requested different
        ok, err = await download_pdf(pdf_url, pdf_path)
        if not ok:
            await context.bot.send_message(chat_id, f"⚠️ خطأ أثناء تحميل الملف: {err}")
            return
        ok, err = await render_page_to_image(pdf_path, page, image_path)
        if not ok:
            await context.bot.send_message(chat_id, f"⚠️ لم أستطع تحويل الصفحة: {err}")
            return
        total_pages = BOOKS.get(subject, {}).get("pages") if subject in BOOKS else NOTES.get(subject, {}).get("pages")
        caption = f"📖 {subject} - صفحة {page}\n📌 مطور: {DEVELOPER_NAME}"
        with open(image_path, "rb") as ph:
            keyboard = build_nav_keyboard(subject, page, total_pages)
            await context.bot.send_photo(chat_id=chat_id, photo=ph, caption=caption, reply_markup=keyboard)
        # cleanup small files (optional)
        try:
            if os.path.exists(image_path):
                os.remove(image_path)
        except: pass
    except Exception as e:
        logger.exception("send_page_by_subject error")
        try:
            await context.bot.send_message(chat_id, "⚠️ حدث خطأ داخلي أثناء تجهيز الصفحة.")
        except: pass

# ---------- Main ----------
def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is required.")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("بوت جاهز ويشتغل بـ polling() ...")
    # run polling (Render supports running long-running processes)
    app.run_polling()

if __name__ == "__main__":
    main()
