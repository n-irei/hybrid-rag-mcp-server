"""
hybrid-rag-pdf-jp をラップする MCP サーバー

起動前の確認事項:
  - Ollama が起動済みで nomic-embed-text がインストール済み
  - ANTHROPIC_API_KEY が設定済み
  - hybrid-rag-pdf-jp の chroma_db が構築済み
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

# ── パス解決 ──────────────────────────────────────────────
_HERE = Path(__file__).parent

RAG_PROJECT_PATH = os.environ.get(
    "RAG_PROJECT_PATH",
    str(_HERE.parent / "hybrid-rag-pdf-jp"),
)

CHROMA_DB_PATH = os.environ.get(
    "CHROMA_DB_PATH",
    str(_HERE.parent / "hybrid-rag-pdf-jp" / "chroma_db"),
)

# hybrid-rag-pdf-jp を import パスに追加
sys.path.insert(0, RAG_PROJECT_PATH)
import rag  # type: ignore  # noqa: E402
# ────────────────────────────────────────────────────────

mcp = FastMCP("hybrid-rag-pdf-jp MCP Server")


def _get_vectorstore():
    """CHROMA_DB_PATH を適用して vectorstore を返す。"""
    rag.CHROMA_DIR = CHROMA_DB_PATH
    return rag.load_vectorstore()


@mcp.tool()
def search_pdf(query: str) -> str:
    """
    PDF 内をベクトル検索して関連チャンクを返す。

    Args:
        query: 検索クエリ（日本語可）

    Returns:
        上位 4 チャンクのテキストとページ番号
    """
    try:
        vectorstore = _get_vectorstore()
        retriever = vectorstore.as_retriever(search_kwargs={"k": 4})
        docs = retriever.invoke(query)

        if not docs:
            return "関連するドキュメントが見つかりませんでした。"

        results = []
        for i, doc in enumerate(docs, 1):
            page = doc.metadata.get("page")
            page_str = str(page + 1) if isinstance(page, int) else "不明"
            results.append(
                f"【チャンク {i}】（ページ: {page_str}）\n{doc.page_content}"
            )

        return "\n\n".join(results)

    except Exception as e:
        return f"検索エラー: {type(e).__name__}: {e}"


@mcp.tool()
def get_pdf_info() -> str:
    """
    ChromaDB に登録済みの PDF 情報を返す。

    Returns:
        チャンク数・ソースファイル名・DB パス
    """
    try:
        vectorstore = _get_vectorstore()
        collection = vectorstore._collection
        count = collection.count()

        sample = collection.get(limit=10)
        sources: set[str] = set()
        for meta in sample.get("metadatas", []):
            if meta and "source" in meta:
                sources.add(Path(meta["source"]).name)

        source_list = "、".join(sorted(sources)) if sources else "不明"

        return (
            f"登録チャンク数: {count}\n"
            f"ソースファイル: {source_list}\n"
            f"ChromaDB パス: {CHROMA_DB_PATH}"
        )

    except Exception as e:
        return f"情報取得エラー: {type(e).__name__}: {e}"


if __name__ == "__main__":
    mcp.run()
