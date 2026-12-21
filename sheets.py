import os
import json
import base64
import time
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive',
]

SPREADSHEET_ID = os.environ['GOOGLE_SPREADSHEET_ID']
SHEET_NAME = '記帳'
MEMORY_SHEET_NAME = '商家記憶'
CATEGORY_SHEET_NAME = '自訂分類'
HEADERS = ['日期', '時間', '金額', '商家', '來源', '分類', '備註']


_client = None
_spreadsheet = None
_worksheets: dict = {}
_cat_cache = {'value': None, 'time': 0.0}
CAT_CACHE_TTL = 300  # 秒


def _get_spreadsheet():
    """連線只建立一次，之後重複使用（原本每次呼叫都重新登入，每次多花約 1 秒）"""
    global _client, _spreadsheet
    if _spreadsheet is None:
        _client = _get_client()
        _spreadsheet = _client.open_by_key(SPREADSHEET_ID)
    return _spreadsheet


def _worksheet(name: str, rows: int, cols: int, headers: list):
    if name in _worksheets:
        return _worksheets[name]
    spreadsheet = _get_spreadsheet()
    try:
        sheet = spreadsheet.worksheet(name)
    except gspread.WorksheetNotFound:
        sheet = spreadsheet.add_worksheet(title=name, rows=rows, cols=cols)
        sheet.append_row(headers)
        sheet.freeze(rows=1)
    _worksheets[name] = sheet
    return sheet


def _reset_connection():
    """連線出錯時清掉快取，下次重新建立"""
    global _client, _spreadsheet
    _client = None
    _spreadsheet = None
    _worksheets.clear()


def _get_client():
    google_creds = os.environ.get('GOOGLE_CREDENTIALS')
    if google_creds:
        # 支援 base64 編碼或純 JSON
        try:
            decoded = base64.b64decode(google_creds).decode('utf-8')
            info = json.loads(decoded)
        except Exception:
            info = json.loads(google_creds)
        creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    else:
        creds = Credentials.from_service_account_file('credentials.json', scopes=SCOPES)
    return gspread.authorize(creds)


def warm_up() -> bool:
    """預先建立 Google Sheets 連線並載入分類，讓第一筆記帳不用再等。成功回傳 True"""
    try:
        _get_sheet()
        _get_memory_sheet()
        _get_category_sheet()
        get_custom_categories()
        return True
    except Exception as e:
        print(f'[sheets] warm_up error: {e}')
        _reset_connection()
        return False


def _get_sheet():
    return _worksheet(SHEET_NAME, 5000, 10, HEADERS)


def _get_memory_sheet():
    return _worksheet(MEMORY_SHEET_NAME, 1000, 2, ['商家', '分類'])


def _get_category_sheet():
    return _worksheet(CATEGORY_SHEET_NAME, 100, 1, ['分類'])


def get_custom_categories() -> list[str]:
    """從 Sheets 取得自訂分類清單（快取 5 分鐘）"""
    now = time.time()
    if _cat_cache['value'] is not None and now - _cat_cache['time'] < CAT_CACHE_TTL:
        return _cat_cache['value']
    try:
        sheet = _get_category_sheet()
        records = sheet.get_all_records()
        cats = [row['分類'] for row in records if row.get('分類')]
        _cat_cache['value'] = cats
        _cat_cache['time'] = now
        return cats
    except Exception as e:
        print(f'[sheets] get_custom_categories error: {e}')
        _reset_connection()
    return _cat_cache['value'] or []


def add_custom_category(category: str) -> bool:
    """新增自訂分類"""
    try:
        sheet = _get_category_sheet()
        records = sheet.get_all_records()
        if any(row.get('分類') == category for row in records):
            return False  # 已存在
        sheet.append_row([category])
        _cat_cache['value'] = None
        return True
    except Exception as e:
        print(f'[sheets] add_custom_category error: {e}')
    return False


def delete_custom_category(category: str) -> bool:
    """刪除自訂分類"""
    try:
        sheet = _get_category_sheet()
        records = sheet.get_all_records()
        for i, row in enumerate(records, start=2):
            if row.get('分類') == category:
                sheet.delete_rows(i)
                _cat_cache['value'] = None
                return True
    except Exception as e:
        print(f'[sheets] delete_custom_category error: {e}')
    return False


def get_merchant_category(merchant: str) -> str | None:
    """查詢商家的記憶分類，找不到回傳 None"""
    try:
        sheet = _get_memory_sheet()
        records = sheet.get_all_records()
        for row in records:
            if row.get('商家') == merchant:
                return row.get('分類')
    except Exception as e:
        print(f'[sheets] get_merchant_category error: {e}')
    return None


def save_merchant_category(merchant: str, category: str) -> None:
    """儲存或更新商家分類記憶"""
    try:
        sheet = _get_memory_sheet()
        records = sheet.get_all_records()
        for i, row in enumerate(records, start=2):
            if row.get('商家') == merchant:
                sheet.update_cell(i, 2, category)
                return
        sheet.append_row([merchant, category])
    except Exception as e:
        print(f'[sheets] save_merchant_category error: {e}')


def append_transaction(transaction: dict) -> bool:
    try:
        sheet = _get_sheet()
        sheet.append_row([
            transaction['date'],
            transaction['time'],
            transaction['amount'],
            transaction['merchant'],
            transaction['source'],
            transaction.get('category', ''),
            transaction.get('note', ''),
        ])
        return True
    except Exception as e:
        print(f'[sheets] append error: {e}')
        return False


def get_last_transaction() -> dict | None:
    """回傳最後一筆記帳資料"""
    try:
        sheet = _get_sheet()
        rows = sheet.get_all_records()
        return rows[-1] if rows else None
    except Exception as e:
        print(f'[sheets] get_last error: {e}')
    return None


def delete_last_transaction() -> bool:
    """刪除最後一筆記帳"""
    try:
        sheet = _get_sheet()
        last_row = len(sheet.get_all_values())
        if last_row <= 1:
            return False
        sheet.delete_rows(last_row)
        return True
    except Exception as e:
        print(f'[sheets] delete_last error: {e}')
    return False


def get_monthly_summary(year: str, month: str) -> dict:
    try:
        sheet = _get_sheet()
        rows = sheet.get_all_records()
        prefix = f"{year}/{month.zfill(2)}"

        total = 0
        by_source = {}
        by_category = {}
        for row in rows:
            if str(row.get('日期', '')).startswith(prefix):
                amount = int(row.get('金額', 0))
                source = row.get('來源', '其他')
                category = row.get('分類') or '📦 其他'
                total += amount
                by_source[source] = by_source.get(source, 0) + amount
                by_category[category] = by_category.get(category, 0) + amount

        return {'total': total, 'by_source': by_source, 'by_category': by_category}
    except Exception as e:
        print(f'[sheets] summary error: {e}')
        return {'total': 0, 'by_source': {}, 'by_category': {}}
