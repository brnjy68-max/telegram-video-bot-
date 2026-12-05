import os
import time
import requests
import replicate
import telebot
from telebot import types

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "9246074639:AAFRmUu76izejT8Umyxhx4aBMGDiJvXo7Kk")
REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN", "R8_d1vPgebJVfT8DLQ7VpOrRhqEc8NtgXa1LN9FG")

CUSTOM_MODEL = "برنجي/Brnji:0.0.1"
UPSCALE_MODEL = os.getenv(
    "UPSCALE_MODEL",
    "nightmareai/real-esrgan:f121d64052865b638036a1b3e234195462939c70a36f904c0f4d862796a0b099",
)

MODELS_MAP = {
    "luma": os.getenv("MODEL_LUMA", CUSTOM_MODEL),
    "minimax": os.getenv("MODEL_MINIMAX", CUSTOM_MODEL),
    "kling": os.getenv("MODEL_KLING", CUSTOM_MODEL),
    "wan": os.getenv("MODEL_WAN", CUSTOM_MODEL),
    "image-to-video": os.getenv("MODEL_I2V", CUSTOM_MODEL),
}

os.environ["REPLICATE_API_TOKEN"] = REPLICATE_API_TOKEN

bot = telebot.TeleBot(TELEGRAM_TOKEN, parse_mode="HTML")
user_settings = {}


def get_user_config(user_id):
    if user_id not in user_settings:
        user_settings[user_id] = {
            "model_key": "luma",
            "type": "cinematic",
            "duration": 5,
            "upscale": True,
        }
    return user_settings[user_id]


def upscale_image_if_enabled(image_url, enabled):
    if not enabled:
        return image_url

    output = replicate.run(
        UPSCALE_MODEL,
        input={
            "image": image_url,
            "scale": 2,
        },
    )
    if isinstance(output, (list, tuple)) and output:
        return str(output[0])
    return str(output) if output else image_url


def set_hd_state(message, state_text):
    cfg = get_user_config(message.from_user.id)
    val = (state_text or "").strip().lower()

    if val in ["on", "تشغيل", "تفعيل", "1", "true", "hd", "رفع الدقة الصور", "رفع دقة الصور"]:
        cfg["upscale"] = True
        bot.reply_to(
            message,
            "تم <b>تفعيل</b> وضع <b>HD</b> (رفع دقة الصور).",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        return True

    if val in ["off", "ايقاف", "إيقاف", "تعطيل", "0", "false"]:
        cfg["upscale"] = False
        bot.reply_to(
            message,
            "تم <b>إيقاف</b> وضع <b>HD</b> (رفع دقة الصور).",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        return True

    return False


@bot.message_handler(commands=["start"])
def handle_start(message):
    cfg = get_user_config(message.from_user.id)
    hd_status = "مفعّل" if cfg["upscale"] else "متوقف"
    text = (
        "أهلاً بك في بوت تحويل الصور إلى فيديو بالذكاء الاصطناعي!\n\n"
        f"• النموذج الحالي: <b>{cfg['model_key']}</b> ({MODELS_MAP.get(cfg['model_key'])})\n"
        f"• النمط الحالي: <b>{cfg['type']}</b>\n"
        f"• المدة الحالية: <b>{cfg['duration']} ثوانٍ</b>\n"
        f"• وضع HD: <b>{hd_status}</b>\n\n"
        "الأوامر المتاحة:\n"
        "/model — اختيار النموذج (luma, minimax, kling, wan, image-to-video)\n"
        "/type — تغيير نمط الفيديو (مثال: <code>/type حركة سينمائية بطيئة</code>)\n"
        "/duration — تغيير مدة الفيديو (مثال: <code>/duration 5</code>)\n"
        "/hd — تفعيل أو إيقاف رفع دقة الصور (<code>/hd تشغيل</code> أو <code>/hd إيقاف</code>)\n\n"
        "أرسل صورة الآن لتحويلها إلى فيديو."
    )
    bot.reply_to(message, text)


@bot.message_handler(func=lambda m: (m.text or "").strip().lower() in ["hd", "رفع الدقة الصور", "رفع دقة الصور"])
def handle_hd_text(message):
    cfg = get_user_config(message.from_user.id)
    if not cfg["upscale"]:
        set_hd_state(message, "تشغيل")
        return

    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    markup.add("تشغيل", "إيقاف")
    msg = bot.reply_to(
        message,
        "وضع <b>HD</b> مفعّل حالياً. اختر <b>تشغيل</b> أو <b>إيقاف</b>:",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, save_hd)


@bot.message_handler(commands=["hd"])
def handle_hd(message):
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and set_hd_state(message, parts[1]):
        return

    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    markup.add("تشغيل", "إيقاف")
    msg = bot.reply_to(
        message,
        "اختر حالة <b>HD</b> (<b>تشغيل</b> أو <b>إيقاف</b>):",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, save_hd)


def save_hd(message):
    if not set_hd_state(message, message.text or ""):
        bot.reply_to(
            message,
            "خيار غير صالح. استخدم /hd أو اختر <b>تشغيل</b> / <b>إيقاف</b>.",
            reply_markup=types.ReplyKeyboardRemove(),
        )


@bot.message_handler(commands=["model"])
def handle_model(message):
    cfg = get_user_config(message.from_user.id)
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) > 1 and parts[1].strip().lower() in MODELS_MAP:
        chosen = parts[1].strip().lower()
        cfg["model_key"] = chosen
        bot.reply_to(
            message,
            f"تم اختيار النموذج: <b>{chosen}</b>",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        return

    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    markup.add("luma", "minimax", "kling", "wan", "image-to-video")
    msg = bot.reply_to(
        message,
        "اختر النموذج المطلوب من الأزرار أو اكتب اسمه:",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, save_model)


def save_model(message):
    cfg = get_user_config(message.from_user.id)
    chosen = (message.text or "").strip().lower()
    if chosen in MODELS_MAP:
        cfg["model_key"] = chosen
        bot.reply_to(
            message,
            f"تم اختيار النموذج: <b>{chosen}</b>",
            reply_markup=types.ReplyKeyboardRemove(),
        )
    else:
        bot.reply_to(
            message,
            "نموذج غير معروف. استخدم /model واختر من القائمة.",
            reply_markup=types.ReplyKeyboardRemove(),
        )


@bot.message_handler(commands=["type"])
def handle_type(message):
    cfg = get_user_config(message.from_user.id)
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) > 1 and parts[1].strip():
        chosen = parts[1].strip()
        cfg["type"] = chosen
        bot.reply_to(
            message,
            f"تم تحديث نمط الفيديو إلى: <b>{chosen}</b>",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        return

    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    markup.add("cinematic", "anime", "realistic", "3d")
    msg = bot.reply_to(
        message,
        "اكتب وصف النمط المطلوب الآن، أو اختر من الأزرار:",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, save_type)


def save_type(message):
    cfg = get_user_config(message.from_user.id)
    chosen = (message.text or "").strip()
    if chosen and not chosen.startswith("/"):
        cfg["type"] = chosen
        bot.reply_to(
            message,
            f"تم تحديث نمط الفيديو إلى: <b>{chosen}</b>",
            reply_markup=types.ReplyKeyboardRemove(),
        )
    else:
        bot.reply_to(
            message,
            "لم يتم إدخال نمط صالح. أعد إرسال /type للمحاولة مرة أخرى.",
            reply_markup=types.ReplyKeyboardRemove(),
        )


@bot.message_handler(commands=["duration"])
def handle_duration(message):
    cfg = get_user_config(message.from_user.id)
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) > 1 and parts[1].strip().isdigit():
        sec = int(parts[1].strip())
        if 1 <= sec <= 30:
            cfg["duration"] = sec
            bot.reply_to(
                message,
                f"تم تحديث مدة الفيديو إلى: <b>{sec} ثوانٍ</b>",
                reply_markup=types.ReplyKeyboardRemove(),
            )
            return

    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    markup.add("3", "5", "8", "10")
    msg = bot.reply_to(
        message,
        "اكتب مدة الفيديو بالثواني (من 1 إلى 30)، أو اختر من الأزرار:",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, save_duration)


def save_duration(message):
    cfg = get_user_config(message.from_user.id)
    raw = (message.text or "").strip()
    if raw.isdigit() and 1 <= int(raw) <= 30:
        cfg["duration"] = int(raw)
        bot.reply_to(
            message,
            f"تم تحديث مدة الفيديو إلى: <b>{cfg['duration']} ثوانٍ</b>",
            reply_markup=types.ReplyKeyboardRemove(),
        )
    else:
        bot.reply_to(
            message,
            "مدة غير صالحة. أرسل رقماً بين 1 و30 عبر /duration.",
            reply_markup=types.ReplyKeyboardRemove(),
        )


@bot.message_handler(content_types=["photo"])
def handle_photo(message):
    cfg = get_user_config(message.from_user.id)
    model_id = MODELS_MAP.get(cfg["model_key"])
    hd_label = "HD مفعّل" if cfg["upscale"] else "HD متوقف"

    status_msg = bot.reply_to(
        message,
        f"جاري تجهيز الصورة ({hd_label}) وتحويلها إلى فيديو ({cfg['model_key']} | {cfg['type']} | {cfg['duration']}s)...",
    )

    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        file_url = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}/{file_info.file_path}"

        processed_image_url = upscale_image_if_enabled(file_url, cfg["upscale"])

        output = replicate.run(
            model_id,
            input={
                "image": processed_image_url,
                "prompt": f"{cfg['type']} motion video from this image",
                "duration": cfg["duration"],
            },
        )

        video_url = str(output[0]) if isinstance(output, (list, tuple)) else str(output)
        video_bytes = requests.get(video_url, timeout=120).content

        bot.delete_message(message.chat.id, status_msg.message_id)
        bot.send_video(
            message.chat.id,
            video_bytes,
            caption=f"النموذج: {cfg['model_key']} | النمط: {cfg['type']} | المدة: {cfg['duration']}s | {hd_label}",
        )
    except Exception as e:
        bot.edit_message_text(
            f"حدث خطأ أثناء إنشاء الفيديو:\n<code>{e}</code>",
            message.chat.id,
            status_msg.message_id,
        )


def run_bot():
    print("البوت شغال الآن...")
    while True:
        try:
            bot.infinity_polling(timeout=10, long_polling_timeout=5, skip_pending=True)
        except Exception as e:
            print(f"انقطع الاتصال، إعادة المحاولة: {e}")
            time.sleep(5)


if __name__ == "__main__":
    run_bot()
