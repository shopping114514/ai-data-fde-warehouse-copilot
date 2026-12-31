"""
Ontology + Knowledge Base Retriever powered by SQLite FTS5 (ADR-0001).
Combines exact metric-alias boosting from business_ontology.yaml with FTS5 full-text search.
"""

import pathlib
import sqlite3
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
ONTOLOGY_PATH = ROOT / "ontology" / "business_ontology.yaml"
KB_DIR = ROOT / "ontology" / "kb_docs"
KB_DB_PATH = ROOT / "data" / "ontology_kb.sqlite"


class OntologyRetriever:
    def __init__(self) -> None:
        self.ontology = yaml.safe_load(ONTOLOGY_PATH.read_text(encoding="utf-8"))
        self._build_fts_index()

    def _build_fts_index(self) -> None:
        KB_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(str(KB_DB_PATH))
        try:
            con.execute("DROP TABLE IF EXISTS kb_fts")
            con.execute("CREATE VIRTUAL TABLE kb_fts USING fts5(doc_id, title, body, tokenize='unicode61')")

            for m in self.ontology.get("metrics", []):
                body = f"{m['name']} {' '.join(m.get('aliases', []))} 表:{m['authoritative_table']} 公式:{m['formula']} 口径:{m['exclusions']}"
                con.execute("INSERT INTO kb_fts VALUES (?, ?, ?)", (m["code"], m["name"], body))

            for md_file in sorted(KB_DIR.glob("*.md")):
                text = md_file.read_text(encoding="utf-8")
                for idx, chunk in enumerate(text.split("\n## ")):
                    lines = chunk.strip().splitlines()
                    if not lines:
                        continue
                    title = lines[0].lstrip("# ").strip()
                    con.execute("INSERT INTO kb_fts VALUES (?, ?, ?)", (f"{md_file.stem}#{idx}", title, chunk.strip()))
            con.commit()
        finally:
            con.close()

    def retrieve(self, query: str, top_k: int = 3) -> list[dict]:
        q_low = query.lower()
        hits: list[dict] = []
        seen_ids: set[str] = set()

        # 1. Exact alias matching from canonical YAML ontology (highest precision)
        for m in self.ontology.get("metrics", []):
            score = 0
            for alias in m.get("aliases", []):
                if alias.lower() in q_low:
                    score += 10
            if m["name"].lower() in q_low or m["code"].lower() in q_low:
                score += 12
            if score > 0:
                seen_ids.add(m["code"])
                hits.append(
                    {
                        "source": "ontology_exact",
                        "doc_id": m["code"],
                        "title": m["name"],
                        "table": m["authoritative_table"],
                        "formula": m["formula"],
                        "exclusions": m["exclusions"],
                        "score": score,
                    }
                )

        # 2. SQLite FTS5 full-text search fallback/enrichment
        tokens = [t for t in query.replace("?", " ").replace("？", " ").split() if len(t) >= 2]
        if tokens:
            fts_query = " OR ".join(f'"{t}"' for t in tokens[:6])
            con = sqlite3.connect(str(KB_DB_PATH))
            try:
                rows = con.execute(
                    "SELECT doc_id, title, body FROM kb_fts WHERE kb_fts MATCH ? LIMIT ?",
                    (fts_query, top_k),
                ).fetchall()
                for doc_id, title, body in rows:
                    if doc_id not in seen_ids:
                        seen_ids.add(doc_id)
                        hits.append(
                            {
                                "source": "sqlite_fts5",
                                "doc_id": doc_id,
                                "title": title,
                                "snippet": body[:220],
                                "score": 5,
                            }
                        )
            except sqlite3.OperationalError:
                pass
            finally:
                con.close()

        hits.sort(key=lambda x: x["score"], reverse=True)
        return hits[:top_k]
