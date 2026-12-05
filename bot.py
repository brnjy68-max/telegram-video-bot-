import os
import time
import replicate
import requests
import telebot

BOT_TOKEN = "9246074639:AAFRmUu76izejT8Umyxhx4aBMGDiJvXo7Kk"
os.environ["REPLICATE_API_TOKEN"] = "R8_I078Z9vxrg0tBXWYzBhKdGiWGbzaA0Q0uohZg"

VIDEO_MODEL = "صاحب_الحساب/اسم_النموذج:رقم_الإصدار"

bot = telebot.TeleBot(BOT_TOKEN)
user_cfg = {}
DEFAULT_CFG = {"style": "smooth motion", "duration": 5}


@bot.message_handler(commands=["start"])
def start(msg):
  bot.reply_to(
      msg,
      "أهلاً! أرسل صورة الآن.\nلتغيير النوع: /type الوصف\nلتغيير المدة: /duration"
      " الرقم",
  )


@bot.message_handler(commands=["type"])
def set_type(msg):
  txt = msg.text.replace("/type", "", 1).strip()
  if not txt:
    bot.reply_to(msg, "اكتب الوصف بعد الأمر، مثال: /type حركة بطيئة")
    return
  user_cfg.setdefault(msg.chat.id, dict(DEFAULT_CFG))["style"] = txt
  print("TYPE:", txt)
  bot.reply_to(msg, f"تم تحديد النوع: {txt}")


@bot.message_handler(commands=["duration"])
def set_dur(msg):
  try:
    d = int(msg.text.replace("/duration", "", 1).strip())
    user_cfg.setdefault(msg.chat.id, dict(DEFAULT_CFG))["duration"] = d
    print("DURATION:", d)
    bot.reply_to(msg, f"تم تحديد المدة: {d} ثواني")
  except Exception:
    bot.reply_to(msg, "اكتب رقماً صحيحاً، مثال: /duration 5")


@bot.message_handler(content_types=["photo"])
def on_photo(msg):
  cfg = user_cfg.get(msg.chat.id, DEFAULT_CFG)
  bot.reply_to(msg, "جاري إنشاء الفيديو...")
  img_file = "in.jpg"
  vid_file = "out.mp4"
  try:
    info = bot.get_file(msg.photo[-1].file_id)
    url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{info.file_path}"
    with open(img_file, "wb") as f:
      f.write(requests.get(url, timeout=30).content)

    with open(img_file, "rb") as img_stream:
      out = replicate.run(
          VIDEO_MODEL,
          input={
              "image": img_stream,
              "prompt": cfg["style"],
              "duration": cfg["duration"],
          },
      )

    res = out[0] if isinstance(out, list) else out
    data = (
        res.read()
        if hasattr(res, "read")
        else requests.get(str(res), timeout=120).content
    )
    with open(vid_file, "wb") as f:
      f.write(data)

    with open(vid_file, "rb") as vid_stream:
      bot.send_video(msg.chat.id, vid_stream)
  except Exception as e:
    bot.reply_to(msg, f"خطأ:\n{e}")
  finally:
    for f in (img_file, vid_file):
      if os.path.exists(f):
        os.remove(f)


print("البوت شغال الآن...")
while True:
  try:
    bot.infinity_polling(
        skip_pending=True, timeout=30, long_polling_timeout=25, non_stop=True
    )
  except Exception as e:
    print(f"انقطع الاتصال، إعادة المحاولة... ({e})")
    time.sleep(3)
