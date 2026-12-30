import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

# 取得対象ページのURL
SOURCE_URL = "https://baseball-freak.com/news/tigers.html"

def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "ja,en-US;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        raw = res.read()
        charset = res.headers.get_content_charset() or "utf-8"
        try:
            return raw.decode(charset, errors="replace")
        except LookupError:
            return raw.decode("utf-8", errors="replace")

def main():
    # 日本時間（JST）の現在日時を取得
    jst = timezone(timedelta(hours=9))
    now = datetime.now(jst)
    yyyy = now.strftime("%Y")
    mm = now.strftime("%m")
    dd = now.strftime("%d")
    m_int = now.month
    d_int = now.day

    # 手動実行(Run workflow)の時だけ True になる
    force_update = os.environ.get("FORCE_UPDATE", "").lower() == "true"

    print(f"実行日時 (JST): {now.strftime('%Y/%m/%d %H:%M:%S')} (強制更新: {force_update})")

    target_dir = os.path.join("data", yyyy)
    target_file = os.path.join(target_dir, f"{mm}.html")

    existing_content = ""
    if os.path.exists(target_file):
        with open(target_file, "r", encoding="utf-8") as f:
            existing_content = f.read()

    # 日付検索用の正規表現パターン（例: 12月30日 または 2026/12/30）
    date_pattern = rf"(?<!\d)0?{m_int}月\s*0?{d_int}日"
    existing_same_day = re.compile(
        rf"<h3\b[^>]*class=['\"][^'\"]*bar3[^'\"]*['\"][^>]*>(?:(?!</h3>).)*?(?:{date_pattern}|{yyyy}/{mm}/{dd})(?:(?!</h3>).)*?</h3>\s*<ul\b[^>]*class=['\"][^'\"]*nb-list[^'\"]*['\"][^>]*>.*?</ul>",
        re.IGNORECASE | re.DOTALL,
    )

    # 定期実行時、すでに今日の記事(<li>あり)が登録済みなら、元サイトへアクセスせず即終了する
    existing_match = existing_same_day.search(existing_content) if existing_content else None
    if existing_match and "<li" in existing_match.group(0).lower() and not force_update:
        print(f"本日（{m_int}月{d_int}日）の記事はすでに登録済みのため、チェックをスキップして終了します。")
        return

    # 1. ニュース元ページを取得
    html = fetch_html(SOURCE_URL)

    # 2. 本日の日付に一致する <h3 class='bar3'>...</h3> と <ul class="nb-list">...</ul> を抽出
    block_pattern = re.compile(
        rf"(<h3\b[^>]*class=['\"][^'\"]*bar3[^'\"]*['\"][^>]*>(?:(?!</h3>).)*?{date_pattern}(?:(?!</h3>).)*?</h3>\s*<ul\b[^>]*class=['\"][^'\"]*nb-list[^'\"]*['\"][^>]*>.*?</ul>)",
        re.IGNORECASE | re.DOTALL,
    )

    match = block_pattern.search(html)
    if not match:
        print(f"本日（{m_int}月{d_int}日）の記事はまだ公開されていません。次回チェックまで待機します。")
        return

    today_block = match.group(1).strip()
    if "<li" not in today_block.lower():
        print("記事項目(<li>)が空のためスキップします。")
        return

    # 3. 保存先フォルダ作成＆ファイル書き込み
    os.makedirs(target_dir, exist_ok=True)

    if existing_content.strip():
        if existing_match:
            new_content = existing_same_day.sub(lambda _: today_block, existing_content, count=1)
            print(f"{target_file} の本日分を最新記事で更新しました。")
        else:
            new_content = f"{today_block}\n\n{existing_content.lstrip()}"
            print(f"{target_file} の先頭に本日分を追加しました。")
    else:
        new_content = f"{today_block}\n"
        print(f"{target_file} を新規作成して本日分を保存しました。")

    with open(target_file, "w", encoding="utf-8") as f:
        f.write(new_content)

if __name__ == "__main__":
    main()
