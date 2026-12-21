"""一次性設定：在 LINE 聊天室下方建立「🔄 重啟」按鈕（Rich Menu）。

用法（在本機執行，不用部署）：
    python3 setup_richmenu.py

重複執行是安全的：會先刪掉舊的同名選單再重建。
需要 Pillow（只在本機用，不在 requirements.txt 裡）：pip install pillow
"""
import io
import os

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont
from linebot.v3.messaging import (
    ApiClient, Configuration, MessagingApi, MessagingApiBlob,
    RichMenuRequest, RichMenuSize, RichMenuArea, RichMenuBounds, MessageAction,
)

load_dotenv()

MENU_NAME = 'restart-menu'
WIDTH, HEIGHT = 2500, 843
FONT_PATH = '/System/Library/Fonts/STHeiti Medium.ttc'  # macOS 內建繁中字型


def make_image() -> bytes:
    img = Image.new('RGB', (WIDTH, HEIGHT), '#06C755')  # LINE 綠
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(FONT_PATH, 230)
    sub = ImageFont.truetype(FONT_PATH, 90)

    def centered(text, font, y, fill):
        box = draw.textbbox((0, 0), text, font=font)
        draw.text(((WIDTH - (box[2] - box[0])) / 2, y), text, font=font, fill=fill)

    centered('重啟', title, 240, 'white')
    centered('機器睡著時點一下，連線成功會通知你', sub, 560, '#E8FFF0')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()


def main():
    config = Configuration(access_token=os.environ['LINE_CHANNEL_ACCESS_TOKEN'])
    with ApiClient(config) as client:
        api = MessagingApi(client)
        blob = MessagingApiBlob(client)

        # 清掉舊的同名選單，避免重複
        for menu in api.get_rich_menu_list().richmenus:
            if menu.name == MENU_NAME:
                api.delete_rich_menu(menu.rich_menu_id)
                print(f'已刪除舊選單 {menu.rich_menu_id}')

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


if __name__ == '__main__':
    main()
