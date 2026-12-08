# 蘇菲餘白

https://sophieyubai.com/

影片資料：`data/videos.json`，欄位說明見 [data/README.md](data/README.md)。

主機：Cloudflare Workers 靜態網站（`wrangler.jsonc`，Workers Builds 連 GitHub main，push 後自動部署）。`html_handling` 設 `none`，`.html` 網址照原樣回 200；首頁與 `/letters/` 的對應、舊網址轉址寫在 `_redirects`，安全標頭與快取寫在 `_headers`，不上傳的檔列在 `.assetsignore`。GitHub Pages 設定保留當退路（DNS 指回 GitHub 即可）。
