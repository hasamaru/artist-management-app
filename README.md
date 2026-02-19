# 🎵 アーティスト・マネジメント向け経理管理アプリ

売上・経費の入力から収益分配の自動計算、Stock残高管理を行うWebアプリです。

## 機能

- **案件入力**: 売上・経費を入力し、粗利および各分配額（Artist 25% / Management 20% / Stock 30% / Tax 25%）を自動計算
- **Stock使用入力**: 家賃・ツール費など共益費をStockから支払い記録
- **ダッシュボード**: 月次サマリー、担当者別Stock貢献度、Stock残高、使用内訳を可視化
- **データ一覧・編集**: 入力済みデータの確認・編集・削除
- **担当者管理**: 管理者がメンバーを追加・編集・無効化（パスワード保護）

## ローカル実行

```bash
pip install -r requirements.txt
streamlit run app.py
```

ブラウザで http://localhost:8501 にアクセス

## 管理者ログイン

- デフォルトパスワード: `admin1234`
- 本番環境では環境変数 `ADMIN_PASSWORD` で変更可能

```bash
# ローカルで変更する場合
ADMIN_PASSWORD=yourpassword streamlit run app.py
```

## Streamlit Community Cloud でのデプロイ

1. このリポジトリを GitHub にフォークまたはクローン
2. [share.streamlit.io](https://share.streamlit.io) にアクセス
3. 「New app」→ GitHubリポジトリを選択 → `app.py` を指定してデプロイ
4. 「Advanced settings」→「Secrets」に以下を設定（任意）:

```toml
ADMIN_PASSWORD = "your_secure_password"
```

## データ永続化について

Streamlit Community Cloud はサーバーが定期的に再起動されるため、SQLiteのデータが消える場合があります。

**対策オプション:**
- **Google Sheets API**: `gspread` + `google-auth` を使用してスプレッドシートにデータ保存
- **Supabase**: 無料のPostgreSQL as a Service
- **Streamlit gsheets-connection**: Streamlit公式のGoogle Sheetsコネクタ

担当者マスタ（`DEFAULT_MEMBERS`）は `database.py` にコードで定義されているため、再起動後も自動復元されます。

## 技術スタック

- **フレームワーク**: Streamlit
- **グラフ**: Plotly
- **データ**: SQLite (ローカル完結)
- **言語**: Python 3.9+
