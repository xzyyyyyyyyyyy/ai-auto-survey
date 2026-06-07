import sqlite3
import json
import os

def init_db(db_path):
    """初始化数据库并创建数据表"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 创建 papers 表，包含 LLM 提取的核心字段，title 设为 UNIQUE 防止重复插入
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS papers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT UNIQUE,
            problem TEXT,
            key_idea TEXT,
            method TEXT,
            dataset_or_scenario TEXT,
            metrics TEXT,
            results_summary TEXT,
            innovation_type TEXT,
            limitations TEXT,
            best_fit_category TEXT,
            confidence_level REAL
        )
    ''')
    conn.commit()
    return conn

def normalize_text(value):
    """SQLite text columns need scalars; stringify nested extracted fields."""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return value

def load_data_to_db():
    """读取 JSONL 文件并装载进 SQLite"""
    db_dir = "database"
    if not os.path.exists(db_dir):
        os.makedirs(db_dir)

    db_path = os.path.join(db_dir, "papers.db")
    jsonl_path = "data/paper_cards.jsonl"

    if not os.path.exists(jsonl_path):
        print(f"⚠️ 未找到数据文件: {jsonl_path}，请确认上游流水线已成功执行。")
        return

    conn = init_db(db_path)
    cursor = conn.cursor()
    success_count = 0

    print("⏳ 开始将 JSONL 数据装载至 SQLite 数据库...")
    with open(jsonl_path, 'r', encoding='utf-8') as f:
        for line in f:
            if not line.strip(): 
                continue
            try:
                card = json.loads(line)
                
                # 处理可能为列表的字段 (比如 innovation_type)
                innovation = card.get('innovation_type', [])
                if isinstance(innovation, list):
                    innovation = ", ".join(innovation)

                # 使用 REPLACE INTO 确保同一篇论文不会被重复插入
                cursor.execute('''
                    REPLACE INTO papers
                    (title, problem, key_idea, method, dataset_or_scenario, metrics, results_summary, innovation_type, limitations, best_fit_category, confidence_level)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    normalize_text(card.get('title')),
                    normalize_text(card.get('problem')),
                    normalize_text(card.get('key_idea')),
                    normalize_text(card.get('method')),
                    normalize_text(card.get('dataset_or_scenario')),
                    normalize_text(card.get('metrics')),
                    normalize_text(card.get('results_summary')),
                    normalize_text(innovation),
                    normalize_text(card.get('limitations')),
                    normalize_text(card.get('best_fit_category')),
                    float(card.get('confidence_level', 0.5))
                ))
                success_count += 1
            except Exception as e:
                print(f"❌ 插入失败: {e}")

    conn.commit()
    conn.close()
    print(f"✅ 成功将 {success_count} 条记录装载进数据库 (database/papers.db)！")

if __name__ == "__main__":
    load_data_to_db()
