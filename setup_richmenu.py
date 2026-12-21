"""一次性設定：在 LINE 聊天室下方建立「重啟」按鈕（Rich Menu）。

用法（在本機執行，不用部署）：
    python3 setup_richmenu.py

重複執行是安全的：先建立並啟用新選單，成功後才刪掉舊的同名選單。
需要 Pillow（只在本機用，不在 requirements.txt 裡）：pip install pillow
圖片用 macOS 內建的繁中字型繪製，換平台要改 FONT。
"""
import io
import math
import os

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
from linebot.v3.messaging import (
    ApiClient, Configuration, MessagingApi, MessagingApiBlob,
    RichMenuRequest, RichMenuSize, RichMenuArea, RichMenuBounds, MessageAction,
)

load_dotenv()

MENU_NAME = 'restart-menu'
FONT = '/System/Library/Fonts/STHeiti Medium.ttc'
WIDTH, HEIGHT, S = 2500, 640, 3   # S：3 倍尺寸繪製再縮小，邊緣更平滑
W, H = WIDTH * S, HEIGHT * S
DY = 40  # 機器人整體往下移（上方留白）


def F(size):
    return ImageFont.truetype(FONT, int(size * S))


def sc(*v):
    return tuple(int(x * S) for x in v)


def scr(*v):
    return tuple(int((x + (DY if i % 2 else 0)) * S) for i, x in enumerate(v))


def gradient(c1, c2, mix=0.5):
    g = Image.linear_gradient('L')
    v = g.resize((W, H))
    h = g.rotate(90, expand=True).resize((W, H))
    return ImageOps.colorize(Image.blend(v, h, mix), black=c1, white=c2).convert('RGBA')


def grad_rrect(img, box, radius, c1, c2, dy=0):
    x0, y0, x1, y1 = sc(box[0], box[1] + dy, box[2], box[3] + dy)
    w, h = x1 - x0, y1 - y0
    col = ImageOps.colorize(Image.linear_gradient('L').resize((w, h)), black=c1, white=c2).convert('RGBA')
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=int(radius * S), fill=255)
    img.paste(col, (x0, y0), mask)


def blur_layer(draw_fn, radius):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    return layer.filter(ImageFilter.GaussianBlur(radius * S))


def refresh_icon(d, cx, cy, r, w, color):
    box = (cx - r, cy - r, cx + r, cy + r)
    for start, end in ((-70, 70), (110, 250)):
        d.arc(box, start=start, end=end, fill=color, width=w)
        a = math.radians(end)
        px, py = cx + r * math.cos(a), cy + r * math.sin(a)
        tang = (-math.sin(a), math.cos(a))
        norm = (math.cos(a), math.sin(a))
        L, B = r * 0.62, r * 0.50
        d.polygon([(px + tang[0] * L, py + tang[1] * L),
                   (px + norm[0] * B, py + norm[1] * B),
                   (px - norm[0] * B, py - norm[1] * B)], fill=color)


def _render():
    img = gradient((255, 247, 232), (255, 222, 200), mix=0.7)
    ink = (74, 56, 50, 255)
    cx = 560

    # ---- 機器人 ----
    # 肩膀陰影 + 肩膀（下緣被圖片裁掉，像半身像）
    img = Image.alpha_composite(img, blur_layer(
        lambda d: d.ellipse(scr(300, 520, 820, 700), fill=(120, 70, 40, 70)), 26))
    grad_rrect(img, (300, 420, 820, 760), 150, (250, 252, 255), (205, 214, 228), dy=DY)
    d = ImageDraw.Draw(img)
    # 胸口小燈（睡眠指示燈）
    d.ellipse(scr(cx - 16, 520, cx + 16, 552), fill=(255, 140, 100, 255))
    d.ellipse(scr(cx - 7, 528, cx, 536), fill=(255, 220, 205, 255))
    # 脖子
    d.rounded_rectangle(scr(cx - 55, 392, cx + 55, 440), radius=14 * S, fill=(143, 156, 180, 255))

    # 頭部陰影、耳罩、頭
    img = Image.alpha_composite(img, blur_layer(
        lambda dd: dd.rounded_rectangle(scr(370, 120, 750, 440), radius=130 * S, fill=(90, 60, 40, 80)), 22))
    for ex0, ex1 in ((318, 376), (744, 802)):
        grad_rrect(img, (ex0, 200, ex1, 320), 29, (126, 224, 214), (58, 170, 168), dy=DY)
    grad_rrect(img, (360, 88, 760, 418), 135, (255, 255, 255), (222, 229, 240), dy=DY)
    d = ImageDraw.Draw(img)
    # 頭部高光
    d.arc(scr(372, 100, 372 + 270, 100 + 270), start=185, end=268, fill=(255, 255, 255, 255), width=9 * S)

    # 天線（球的頂端距上緣 50px）
    d.rounded_rectangle(scr(cx - 5, 46, cx + 5, 96), radius=5 * S, fill=(175, 186, 205, 255))
    img = Image.alpha_composite(img, blur_layer(
        lambda dd: dd.ellipse(scr(cx - 28, 14, cx + 28, 58), fill=(255, 122, 89, 120)), 8))
    d = ImageDraw.Draw(img)
    d.ellipse(scr(cx - 22, 10, cx + 22, 54), fill=(255, 122, 89, 255))
    d.ellipse(scr(cx - 12, 17, cx - 2, 27), fill=(255, 214, 200, 255))

    # 螢幕臉
    grad_rrect(img, (392, 138, 728, 362), 105, (28, 40, 68), (46, 62, 100), dy=DY)
    d = ImageDraw.Draw(img)
    gloss = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).rounded_rectangle(scr(404, 146, 716, 214), radius=52 * S, fill=(255, 255, 255, 20))
    img = Image.alpha_composite(img, gloss)

    # 發光的閉眼
    def eyes(dd, color, width):
        for ex in (cx - 85, cx + 85):
            dd.arc(scr(ex - 42, 215, ex + 42, 275), start=15, end=165, fill=color, width=width * S)
    img = Image.alpha_composite(img, blur_layer(lambda dd: eyes(dd, (110, 255, 225, 230), 16), 10))
    d = ImageDraw.Draw(img)
    eyes(d, (150, 255, 235, 255), 11)
    # 腮紅、小嘴
    for bx in (cx - 140, cx + 140):
        d.ellipse(scr(bx - 30, 292, bx + 30, 316), fill=(255, 130, 150, 120))
    d.arc(scr(cx - 20, 278, cx + 20, 310), start=15, end=165, fill=(150, 255, 235, 200), width=6 * S)

    # Zzz
    for x, y, size, alpha in ((880, 190, 92, 255), (960, 120, 68, 210), (1020, 66, 50, 160)):
        d.text(scr(x, y), 'Z', font=F(size), fill=(70, 160, 180, alpha), anchor='mm')

    # ---- 右側文字與小按鈕 ----
    tx = 1160
    d.text(sc(tx, 222), '叫醒記帳機器人', font=F(104), fill=ink, anchor='lm')

    # 小膠囊按鈕（陰影 + 本體）
    px0, py0, px1, py1 = tx, 326, tx + 520, 326 + 140
    img = Image.alpha_composite(img, blur_layer(
        lambda dd: dd.rounded_rectangle(sc(px0, py0 + 14, px1, py1 + 14), radius=70 * S, fill=(255, 100, 60, 110)), 16))
    grad_rrect(img, (px0, py0, px1, py1), 70, (255, 142, 108), (255, 104, 70))
    d = ImageDraw.Draw(img)

    # 閃電 icon + 「重啟」整組，以墨色邊界置中於膠囊
    white = (255, 255, 255, 255)
    font = F(80)
    l, t, r, b = d.textbbox((0, 0), '重啟', font=font, anchor='lt')
    text_w, text_h = r - l, b - t
    bolt_h = 70 * S
    bolt_w = int(bolt_h * 0.76)
    gap = 26 * S
    group_w = bolt_w + gap + text_w
    pill_cx, pill_cy = (px0 + px1) / 2 * S, (py0 + py1) / 2 * S
    gx = pill_cx - group_w / 2
    # 閃電
    unit = [(0.62, 0.0), (0.12, 0.56), (0.46, 0.56), (0.34, 1.0), (0.88, 0.40), (0.54, 0.40)]
    ux0 = min(u[0] for u in unit)
    bolt = [(gx + (u[0] - ux0) * bolt_h, pill_cy - bolt_h / 2 + u[1] * bolt_h) for u in unit]
    d.polygon(bolt, fill=white)
    # 文字：用墨色邊界對齊，避免 CJK 字型上下留白不對稱造成偏移
    d.text((gx + bolt_w + gap - l, pill_cy - (t + b) / 2), '重啟', font=font, fill=white, anchor='lt')

    return img.convert('RGB').resize((WIDTH, HEIGHT), Image.LANCZOS)


def make_image() -> bytes:
    buf = io.BytesIO()
    _render().save(buf, format='PNG', optimize=True)
    return buf.getvalue()


def main():
    config = Configuration(access_token=os.environ['LINE_CHANNEL_ACCESS_TOKEN'])
    with ApiClient(config) as client:
        api = MessagingApi(client)
        blob = MessagingApiBlob(client)

        old_ids = [m.rich_menu_id for m in api.get_rich_menu_list().richmenus if m.name == MENU_NAME]

        created = api.create_rich_menu(RichMenuRequest(
            size=RichMenuSize(width=WIDTH, height=HEIGHT),
            selected=True,  # 預設展開
            name=MENU_NAME,
            chat_bar_text='🔄 點我重啟',
            areas=[RichMenuArea(
                bounds=RichMenuBounds(x=0, y=0, width=WIDTH, height=HEIGHT),
                action=MessageAction(label='重啟', text='重啟'),
            )],
        ))
        menu_id = created.rich_menu_id

        blob.set_rich_menu_image(
            rich_menu_id=menu_id,
            body=bytearray(make_image()),
            _headers={'Content-Type': 'image/png'},
        )
        api.set_default_rich_menu(menu_id)
        print(f'完成！重啟按鈕已設為預設選單：{menu_id}')

        # 新選單啟用成功後，才清掉舊的
        for old in old_ids:
            api.delete_rich_menu(old)
            print(f'已刪除舊選單 {old}')


if __name__ == '__main__':
    main()
