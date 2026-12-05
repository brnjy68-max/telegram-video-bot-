import os
import time
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
import telebot
from telebot import types
import replicate

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

# اضبط المتغيرات في Render -> Environment، أو ضع القيم هنا مباشرة
TELEGRAM_BOT_TOKEN = (
    os.environ.get("TELEGRAM_BOT_TOKEN") or ""
).strip()
REPLICATE_API_TOKEN = (
    os.environ.get("REPLICATE_API_TOKEN") or ""
).strip()

if REPLICATE_API_TOKEN:
    os.environ["REPLICATE_API_TOKEN"] = REPLICATE_API_TOKEN

bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN) if ":" in TELEGRAM_BOT_TOKEN else None

user_configs = {}

MODELS = {
    "4k_pro": {
        "name": "4K Ultra Clarity Pro",
        "id": "philz1337x/clarity-pro-upscaler",
        "type": "upscale_pro",
    },
    "portrait_crystal": {
        "name": "4K Portrait & Skin",
        "id": "philz1337x/crystal-upscaler",
        "type": "crystal",
    },
    "cinematic_relight": {
        "name": "Cinematic Lighting & Grade",
        "id": "black-forest-labs/flux-kontext-pro",
        "type": "cinematic",
    },
    "full_pipeline": {
        "name": "Full Studio: Cinematic + 4K",
        "id": "pipeline",
        "type": "pipeline",
    },
}

LIGHTING_PRESETS = {
    "golden_hour": "Warm golden hour cinematic sunlight, soft rim light, rich filmic contrast, natural skin texture, keep original facial identity and composition unchanged",
    "studio_dramatic": "Dramatic studio chiaroscuro lighting, soft key light, subtle rim light, deep shadows, cinematic color grading, preserve exact facial features and details",
    "neon_cyber": "Cinematic moody night lighting, subtle teal and warm amber rim lights, film grain, high dynamic range, preserve exact face and subject identity",
    "natural_soft": "Soft diffused natural window light, balanced exposure, crisp realistic shadows, clean editorial photography look, preserve exact facial identity",
}


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        return


def start_health_server():
    port = int(os.environ.get("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    logging.info(f"Health server listening on port {port}")


def get_user_config(chat_id):
    if chat_id not in user_configs:
        user_configs[chat_id] = {
            "model": "full_pipeline",
            "scale": 4,
            "lighting": "golden_hour",
            "custom_prompt": None,
        }
    return user_configs[chat_id]


def build_main_keyboard(chat_id):
    cfg = get_user_config(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=1)

    for key, info in MODELS.items():
        prefix = "✅ " if cfg["model"] == key else ""
        markup.add(
            types.InlineKeyboardButton(
                text=f"{prefix}{info['name']}",
                callback_data=f"model:{key}",
            )
        )

    scale_row = [
        types.InlineKeyboardButton(
            text=f"{'✅ ' if cfg['scale'] == s else ''}{s}x Scale",
            callback_data=f"scale:{s}",
        )
        for s in [2, 4]
    ]
    markup.row(*scale_row)

    light_buttons = [
        types.InlineKeyboardButton(
            text=f"{'✅ ' if cfg['lighting'] == k else ''}{k.replace('_', ' ').title()}",
            callback_data=f"light:{k}",
        )
        for k in LIGHTING_PRESETS.keys()
    ]
    markup.row(light_buttons[0], light_buttons[1])
    markup.row(light_buttons[2], light_buttons[3])

    return markup


def extract_output_url(output):
    if isinstance(output, str):
        return output
    if isinstance(output, list) and len(output) > 0:
        first = output[0]
        return first.url if hasattr(first, "url") else str(first)
    if hasattr(output, "url"):
        return output.url
    return str(output)


def run_cinematic_relight(image_url, prompt):
    output = replicate.run(
        "black-forest-labs/flux-kontext-pro",
        input={
            "prompt": prompt,
            "input_image": image_url,
            "aspect_ratio": "match_input_image",
            "output_format": "png",
        },
    )
    return extract_output_url(output)


def run_clarity_pro_upscale(image_url, scale_factor):
    output = replicate.run(
        "philz1337x/clarity-pro-upscaler",
        input={
            "image": image_url,
            "scale_factor": scale_factor,
            "creativity": 0,
            "output_format": "png",
        },
    )
    return extract_output_url(output)


def run_crystal_upscale(image_url, scale_factor):
    output = replicate.run(
        "philz1337x/crystal-upscaler",
        input={
            "image": image_url,
            "scale_factor": scale_factor,
            "output_format": "png",
        },
    )
    return extract_output_url(output)


if bot is not None:
    @bot.message_handler(commands=["start", "help", "settings"])
    def send_welcome(message):
        chat_id = message.chat.id
        cfg = get_user_config(chat_id)
        text = (
            "أساسيات تحسين الصور جاهزة. يمكنك إرسال صورة لتحويلها إلى دقة 4K مع الإضاءة السينمائية.\n\n"
            f"• الوضع الحالي: {MODELS[cfg['model']]['name']}\n"
            f"• التكبير: {cfg['scale']}x\n"
            f"• الإضاءة: {cfg['lighting'].replace('_', ' ').title()}"
        )
        bot.send_message(chat_id, text, reply_markup=build_main_keyboard(chat_id))

    @bot.callback_query_handler(func=lambda call: True)
    def handle_callbacks(call):
        chat_id = call.message.chat.id
        cfg = get_user_config(chat_id)
        action, value = call.data.split(":", 1)

        if action == "model":
            cfg["model"] = value
        elif action == "scale":
            cfg["scale"] = int(value)
        elif action == "light":
            cfg["lighting"] = value
            cfg["custom_prompt"] = None

        bot.answer_callback_query(call.id, "تم التحديث")
        try:
            bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=call.message.message_id,
                reply_markup=build_main_keyboard(chat_id),
            )
        except Exception:
            pass

    @bot.message_handler(content_types=["photo", "document"])
    def handle_image(message):
        chat_id = message.chat.id
        cfg = get_user_config(chat_id)

        if message.content_type == "photo":
            file_id = message.photo[-1].file_id
        elif message.content_type == "document" and message.document.mime_type.startswith("image/"):
            file_id = message.document.file_id
        else:
            bot.reply_to(message, "يرجى إرسال صورة صالحة.")
            return

        status_msg = bot.reply_to(message, "⏳ جاري المعالجة...")

        try:
            file_info = bot.get_file(file_id)
            tg_file_url = (
                f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{file_info.file_path}"
            )

            if message.caption:
                lighting_prompt = (
                    f"{message.caption}, cinematic lighting, realistic skin texture, "
                    "preserve exact facial identity and composition"
                )
            elif cfg["custom_prompt"]:
                lighting_prompt = cfg["custom_prompt"]
            else:
                lighting_prompt = LIGHTING_PRESETS[cfg["lighting"]]

            selected_mode = cfg["model"]
            scale = cfg["scale"]

            if selected_mode == "cinematic_relight":
                bot.edit_message_text("🎬 جاري تطبيق الإضاءة...", chat_id, status_msg.message_id)
                result_url = run_cinematic_relight(tg_file_url, lighting_prompt)

            elif selected_mode == "4k_pro":
                bot.edit_message_text("🔍 جاري رفع الدقة إلى 4K...", chat_id, status_msg.message_id)
                result_url = run_clarity_pro_upscale(tg_file_url, scale)

            elif selected_mode == "portrait_crystal":
                bot.edit_message_text(
                    "👤 جاري تحسين البورتريه...", chat_id, status_msg.message_id
                )
                result_url = run_crystal_upscale(tg_file_url, scale)

            else:
                bot.edit_message_text(
                    "🎬 المرحلة 1: ضبط الإضاءة السينمائية...", chat_id, status_msg.message_id
                )
                relit_url = run_cinematic_relight(tg_file_url, lighting_prompt)

                bot.edit_message_text(
                    f"🔍 المرحلة 2: رفع الدقة إلى 4K...", chat_id, status_msg.message_id
                )
                result_url = run_clarity_pro_upscale(relit_url, scale)

            img_response = requests.get(result_url, timeout=120)
            img_response.raise_for_status()

            bot.send_document(
                chat_id,
                (f"enhanced_4k_{int(time.time())}.png", img_response.content),
                caption="✅ تمت المعالجة بنجاح.",
                reply_to_message_id=message.message_id,
            )
            bot.delete_message(chat_id, status_msg.message_id)

        except Exception as e:
            logging.error(f"Processing error: {e}")
            bot.edit_message_text("❌ حدث خطأ.", chat_id, status_msg.message_id)


if __name__ == "__main__":
    start_health_server()
    while True:
        if bot is None or not REPLICATE_API_TOKEN:
            logging.error(
                "بانتظار ضبط TELEGRAM_BOT_TOKEN (بصيغة صحيحة تحتوي على :) و REPLICATE_API_TOKEN..."
            )
            time.sleep(15)
            continue
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=60)
        except Exception as err:
            logging.error(f"Polling error: {err}")
            time.sleep(5)
