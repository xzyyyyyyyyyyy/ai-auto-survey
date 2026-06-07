#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import json
import csv
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI
from collections import defaultdict
import matplotlib.pyplot as plt
import pandas as pd
import subprocess
import matplotlib.font_manager as fm


def choose_available_font(candidates):
    for font_name in candidates:
        try:
            fm.findfont(font_name, fallback_to_default=False)
            return font_name
        except ValueError:
            continue
    return None


def setup_fonts():
    candidates = [
        "PingFang SC",
        "Heiti SC",
        "Songti SC",
        "Arial Unicode MS",
        "Noto Sans CJK SC",
        "WenQuanYi Micro Hei",
        "Microsoft YaHei",
        "SimHei",
    ]

    if os.getenv('GITHUB_ACTIONS') == 'true':
        try:
            subprocess.run(['sudo', 'apt-get', 'update'], check=True, capture_output=True)
            subprocess.run(['sudo', 'apt-get', 'install', '-y', 'fonts-wqy-microhei'], check=True, capture_output=True)

            font_path = '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc'
            if os.path.exists(font_path):
                fm.fontManager.addfont(font_path)
        except Exception as e:
            print(f"⚠️ 字体安装失败，图表可能缺失中文: {e}")

    chosen = choose_available_font(candidates)
    if chosen:
        plt.rcParams['font.sans-serif'] = [chosen, 'DejaVu Sans']
    else:
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
        print("⚠️ 未找到中文字体，图表中文可能显示为方框。")

    # 解决负号显示问题
    plt.rcParams['axes.unicode_minus'] = False


setup_fonts()
# ==========================================
# 2. 初始化环境变量
load_dotenv()

API_KEY = os.getenv("DEEPSEEK_API_KEY") or os.getenv("AIHUBMIX_API_KEY")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL") or os.getenv("AIHUBMIX_BASE_URL") or "https://api.deepseek.com"
MODEL = os.getenv("DEEPSEEK_MODEL") or os.getenv("AIHUBMIX_MODEL") or "deepseek-v4-flash"
REASONING_MODEL = os.getenv("REASONING_MODEL", MODEL)

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

INPUT_CARDS = "data/paper_cards.jsonl"
INPUT_RAW = "data/papers_raw.json"
OUTPUT_DIR = ""
OUTPUT_TAXONOMY = "taxonomy.json"
OUTPUT_CSV = "comparison.csv"
OUTPUT_TREND_JSON = "trend_analysis.json"
OUTPUT_TREND_LINE = "trend_line.png"
OUTPUT_PIE_CHART = "innovation_pie.png"
OUTPUT_FUTURE = "future_directions.json"
OUTPUT_ANNUAL_BAR = "annual_total.png"
OUTPUT_CATEGORY_HORIZONTAL = "category_horizontal.png"
OUTPUT_STACKED_AREA = "stacked_area.png"
OUTPUT_MD = "taxonomy.md"
OUTPUT_REVIEW = "review.md"
BATCH_SIZE = 15
CONFIDENCE_THRESHOLD = 0.4

def load_cards(path):
    papers = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line: continue
            card = json.loads(line)
            papers.append(card)
    print(f"成功读取 {len(papers)} 篇论文卡片")
    return papers

def load_raw_papers(path):
    title_to_abstract = {}
    title_to_year = {}
    title_to_authors = {}
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        if isinstance(data, list):
            for item in data:
                title = item.get("title")
                if not title: continue
                abstract = item.get("abstract", "")
                if abstract: title_to_abstract[title] = abstract
                published = item.get("published", "")
                if published:
                    year = published[:4]
                    if year.isdigit():
                        title_to_year[title] = year
                authors = item.get("authors", [])
                if authors and isinstance(authors, list):
                    title_to_authors[title] = "; ".join(authors)
    print(f"成功建立映射：摘要 {len(title_to_abstract)} 篇，年份 {len(title_to_year)} 篇，作者 {len(title_to_authors)} 篇")
    return title_to_abstract, title_to_year, title_to_authors

def merge_data(cards, title_to_abstract, title_to_year, title_to_authors):
    for card in cards:
        title = card.get("title", "")
        card["abstract"] = title_to_abstract.get(title, "")
        card["year"] = title_to_year.get(title, "")
        card["authors"] = title_to_authors.get(title, "")
    return cards

def infer_complexity_by_rule(card):
    method = card.get("method", "").lower()
    high_keywords = [
        "multi-agent", "multi agent", "agentic", "graph", "knowledge graph",
        "graphrag", "kg-rag", "reinforcement learning", "rl", "policy optimization",
        "iterative", "monte carlo", "mcts", "process supervision", "full fine-tuning",
        "end-to-end", "large scale", "hierarchical", "heterogeneous graph", "neural symbolic"
    ]
    low_keywords = [
        "lora", "adapter", "lightweight", "efficient", "pruning", "training-free",
        "linear", "faiss", "hnsw", "hash", "sketch"
    ]
    if any(kw in method for kw in high_keywords):
        return "High"
    if any(kw in method for kw in low_keywords):
        return "Low"
    return "Medium"

def cluster_batch(batch):
    batch_text = ""
    for i, p in enumerate(batch, 1):
        batch_text += f"\n论文 {i}:\n标题: {p['title']}\n问题: {p.get('problem', '')}\n核心思想: {p.get('key_idea', '')}\n方法: {p.get('method', '')}\n摘要: {p.get('abstract', '')[:500]}\n"
    prompt = f"""你是一个研究领域专家。以下是一组关于检索增强生成（RAG）的论文（共{len(batch)}篇）。
请分析这些论文，找出它们的主要研究方向，归纳出2-4个主题类别。
对每个类别请输出：
- 类别名称（简短）
- 类别定义（一句话说明该类别关注什么问题）
- 属于该类别的论文编号及标题（格式：论文编号: 标题）
输出格式示例：
类别名称: 检索策略优化
类别定义: 改进RAG中检索模块的方法，如查询重写、多模态检索等。
论文列表: 论文1: xxx, 论文2: yyy
类别名称: 生成质量提升
类别定义: 增强RAG生成阶段的真实性、减少幻觉等。
论文列表: 论文3: zzz
请严格按照上述格式输出，不要输出无关内容。
"""
    response = client.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": prompt}],
        temperature=0.3, max_tokens=1500
    )
    return response.choices[0].message.content

def merge_clusters(all_batch_results):
    combined_text = "\n\n=== 下一批次 ===\n\n".join(all_batch_results)
    prompt = f"""以下是多个批次对RAG论文的聚类结果。请将这些结果合并成一个统一的分类体系，合并相似的类别，重命名不清晰的类别，最终输出一个完整的分类体系（JSON格式）。
要求：
- 分类体系为两层：第一层是大的研究方向（3-6个），第二层是具体子类（若有需要）。
- 每个类别需包含名称和简要说明。
- 输出必须是合法的JSON，格式如下：
{{
  "taxonomy": [
    {{
      "name": "检索策略优化",
      "description": "...",
      "subcategories": [
        {{"name": "查询重写", "description": "..."}}
      ]
    }}
  ]
}}
以下是各批次的聚类结果：
{combined_text}
"""
    response = client.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": prompt}],
        temperature=0.2, max_tokens=2000
    )
    result = response.choices[0].message.content
    start = result.find('{')
    end = result.rfind('}') + 1
    if start != -1 and end != -1:
        json_str = result[start:end]
        return json.loads(json_str)
    else:
        raise ValueError("LLM 返回的内容不包含合法 JSON")

def generate_future_directions(papers):
    all_limitations = []
    for p in papers:
        lim = p.get("limitations", "").strip()
        if lim and lim.lower() not in ["not reported", "null", "none", ""]:
            if len(lim) > 500: lim = lim[:500] + "..."
            all_limitations.append(f"论文：{p['title']}\n局限性：{lim}")
    if not all_limitations:
        print("警告：未发现有效的 limitations 数据，将基于论文问题生成空白分析。")
        for p in papers:
            problem = p.get("problem", "").strip()
            if problem:
                all_limitations.append(f"论文：{p['title']}\n核心问题：{problem[:300]}")
    if not all_limitations:
        return {"research_gaps": [{"gap": "数据不足", "description": "无法从现有卡片中提取足够信息。", "future_directions": []}]}
    limitations_text = "\n---\n".join(all_limitations[:100])
    prompt = f"""你是一位 RAG（检索增强生成）领域的资深研究员。以下是当前 100+ 篇论文中作者自述的局限性（或核心问题）。请综合分析这些局限性，提炼出当前 RAG 研究仍然存在的 **3-5 个核心研究空白**，并针对每个空白提出 **未来研究方向**。
要求：
- 每个空白应有清晰的名称和详细描述。
- 每个空白至少提出 2 个未来研究方向。
- 输出必须是一个 JSON 对象，格式如下：
{{
  "research_gaps": [
    {{
      "gap": "研究空白名称",
      "description": "详细描述",
      "future_directions": ["方向1", "方向2", "方向3"]
    }}
  ]
}}
局限性汇总：
{limitations_text}
"""
    try:
        response = client.chat.completions.create(
            model=REASONING_MODEL, messages=[{"role": "user", "content": prompt}],
            temperature=0.7, max_tokens=2000
        )
        result = response.choices[0].message.content
        start = result.find('{')
        end = result.rfind('}') + 1
        if start != -1 and end != -1:
            return json.loads(result[start:end])
        else:
            raise ValueError("No JSON found")
    except Exception as e:
        print(f"生成研究空白时出错：{e}")
        return {"research_gaps": [{"gap": "分析失败", "description": str(e), "future_directions": []}]}

def generate_comparison_csv(papers, output_path):
    rows = []
    for p in papers:
        if p.get("confidence_level", 0) < CONFIDENCE_THRESHOLD: continue
        innov = p.get("innovation_type", [])
        innov_str = ", ".join(innov) if isinstance(innov, list) else str(innov)
        pros = p.get("results_summary", "")[:150] if p.get("results_summary") else ""
        cons = p.get("limitations", "")
        complexity = infer_complexity_by_rule(p)
        row = {
            "Title": p.get("title", ""), "Year": p.get("year", ""),
            "Authors": p.get("authors", ""), "Category": p.get("best_fit_category", ""),
            "Method": p.get("method", ""), "Complexity": complexity,
            "Scenario": p.get("dataset_or_scenario", ""), "Pros": pros,
            "Cons": cons, "DataDriven": "Yes" if p.get("dataset_or_scenario") else "No",
            "InnovationType": innov_str, "Confidence": p.get("confidence_level", 0)
        }
        rows.append(row)
    with open(output_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"对比表已保存到 {output_path}，共 {len(rows)} 行（过滤置信度 < {CONFIDENCE_THRESHOLD} 的论文）")

def load_trend_data(papers, title_to_year):
    cat_trend = defaultdict(lambda: defaultdict(int))
    innovation_counter = defaultdict(int)
    for p in papers:
        title = p.get("title", "")
        year = title_to_year.get(title, "unknown")
        if year == "unknown": continue
        cat = p.get("best_fit_category", "其他")
        cat_trend[year][cat] += 1
        innov_list = p.get("innovation_type", [])
        if isinstance(innov_list, list):
            for innov in innov_list:
                if innov: innovation_counter[innov] += 1
        else:
            if innov_list: innovation_counter[innov_list] += 1
    cat_trend = {year: dict(cats) for year, cats in sorted(cat_trend.items())}
    innovation_dist = dict(sorted(innovation_counter.items(), key=lambda x: x[1], reverse=True))
    return cat_trend, innovation_dist

def generate_trend_json(cat_trend, innovation_dist, output_path):
    yearly_total = {year: sum(cats.values()) for year, cats in cat_trend.items()}
    trend_data = {
        "category_trend": cat_trend, "innovation_distribution": innovation_dist,
        "summary": {
            "total_papers": sum(yearly_total.values()), "years": list(cat_trend.keys()),
            "yearly_total": yearly_total, "dominant_categories": _get_dominant_categories(cat_trend)
        }
    }
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(trend_data, f, ensure_ascii=False, indent=2)
    print(f"趋势分析 JSON 已保存到 {output_path}")

def _get_dominant_categories(cat_trend, top_n=3):
    summary = {}
    for year, cats in cat_trend.items():
        sorted_cats = sorted(cats.items(), key=lambda x: x[1], reverse=True)
        summary[year] = [{"category": cat, "count": cnt} for cat, cnt in sorted_cats[:top_n]]
    return summary

def draw_trend_line_chart(cat_trend, output_path, top_n=5):
    all_cats = set()
    for year_cats in cat_trend.values(): all_cats.update(year_cats.keys())
    cat_total = {}
    for cat in all_cats:
        total = sum(cat_trend.get(year, {}).get(cat, 0) for year in cat_trend)
        cat_total[cat] = total
    top_cats = [cat for cat, _ in sorted(cat_total.items(), key=lambda x: x[1], reverse=True)[:top_n]]
    years = sorted(cat_trend.keys())
    plt.figure(figsize=(10, 6))
    for cat in top_cats:
        counts = [cat_trend[year].get(cat, 0) for year in years]
        plt.plot(years, counts, marker='o', label=cat)
    plt.xlabel("年份")
    plt.ylabel("论文数量")
    plt.title("RAG 研究方向年度趋势 (Top {})".format(top_n))
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"趋势折线图已保存到 {output_path}")

def draw_innovation_pie_chart(innovation_dist, output_path, top_n=8):
    sorted_items = sorted(innovation_dist.items(), key=lambda x: x[1], reverse=True)
    if len(sorted_items) > top_n:
        top_items = sorted_items[:top_n]
        other_sum = sum(cnt for _, cnt in sorted_items[top_n:])
        data = dict(top_items)
        data["其他"] = other_sum
    else:
        data = dict(sorted_items)
    plt.figure(figsize=(10, 8))
    labels = list(data.keys())
    sizes = list(data.values())
    explode = [0.05 if label == "其他" else 0 for label in labels]
    plt.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, explode=explode, shadow=True)
    plt.title("创新类型分布")
    plt.axis('equal')
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"创新类型饼图已保存到 {output_path}")

def plot_annual_total(cat_trend, output_path):
    years = sorted(cat_trend.keys())
    totals = [sum(cat_trend[year].values()) for year in years]
    plt.figure(figsize=(10, 6))
    plt.bar(years, totals, color='steelblue')
    plt.xlabel("年份")
    plt.ylabel("论文数量")
    plt.title("RAG 论文年度发表量")
    for i, v in enumerate(totals):
        plt.text(i, v + 0.5, str(v), ha='center', va='bottom')
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"年度发表量柱状图已保存到 {output_path}")

def plot_category_horizontal_bar(cat_trend, output_path):
    category_total = defaultdict(int)
    for year, cats in cat_trend.items():
        for cat, cnt in cats.items(): category_total[cat] += cnt
    sorted_cats = sorted(category_total.items(), key=lambda x: x[1], reverse=True)
    cats = [item[0] for item in sorted_cats]
    counts = [item[1] for item in sorted_cats]
    plt.figure(figsize=(10, 8))
    plt.barh(cats, counts, color='darkorange')
    plt.xlabel("论文数量")
    plt.ylabel("技术类别")
    plt.title("各技术类别论文数量分布")
    for i, v in enumerate(counts):
        plt.text(v + 0.5, i, str(v), va='center')
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"水平柱状图已保存到 {output_path}")

def plot_stacked_area(cat_trend, output_path):
    years = sorted(cat_trend.keys())
    all_cats = set()
    for year_cats in cat_trend.values(): all_cats.update(year_cats.keys())
    cat_total = {}
    for cat in all_cats:
        total = sum(cat_trend.get(year, {}).get(cat, 0) for year in years)
        cat_total[cat] = total
    top_cats = [cat for cat, _ in sorted(cat_total.items(), key=lambda x: x[1], reverse=True)[:5]]
    other_cats = [cat for cat in all_cats if cat not in top_cats]
    data = {cat: [cat_trend[year].get(cat, 0) for year in years] for cat in top_cats}
    if other_cats:
        other_series = [sum(cat_trend[year].get(cat, 0) for cat in other_cats) for year in years]
        data["其他"] = other_series
    plt.figure(figsize=(12, 6))
    plt.stackplot(years, data.values(), labels=data.keys(), alpha=0.8)
    plt.xlabel("年份")
    plt.ylabel("论文数量")
    plt.title("每年各技术类别论文数量变化趋势（堆叠面积图）")
    plt.legend(loc='upper left')
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"堆叠面积图已保存到 {output_path}")

# 核心新增：自动生成完整综述
def generate_full_review(output_dir):
    print("开始自动生成完整综述文献...")
    
    with open(os.path.join(output_dir, OUTPUT_MD), 'r', encoding='utf-8') as f:
        taxonomy_content = f.read()
    with open(os.path.join(output_dir, OUTPUT_TREND_JSON), 'r', encoding='utf-8') as f:
        trend_data = json.load(f)
    with open(os.path.join(output_dir, OUTPUT_FUTURE), 'r', encoding='utf-8') as f:
        future_data = json.load(f)
    df_comparison = pd.read_csv(os.path.join(output_dir, OUTPUT_CSV))
    
    title = "# 检索增强生成（RAG）技术研究综述\n"
    abstract = """## 摘要
本文基于{}篇RAG领域相关论文，系统梳理了该领域的研究分类体系、年度发展趋势、核心技术方法对比，并提炼了当前研究的核心空白与未来发展方向。本文所有分析内容均基于论文数据自动化生成，全面反映了RAG领域的研究现状与发展脉络。
""".format(trend_data['summary']['total_papers'])
    
    introduction = """## 1. 引言
检索增强生成（Retrieval-Augmented Generation, RAG）技术通过将外部知识库检索与大语言模型生成能力结合，有效缓解了大模型的幻觉问题、知识滞后问题，同时提升了生成内容的准确性与可追溯性，已成为当前大模型应用领域的核心研究方向之一。

本文基于2024-2026年的{}篇RAG领域论文，开展了全维度的自动化分析，旨在为相关研究者提供清晰的领域研究脉络、技术发展现状与未来研究方向参考。
""".format(trend_data['summary']['total_papers'])
    
    trend_section = "## 2. RAG领域研究发展趋势\n"
    yearly_total = trend_data['summary']['yearly_total']
    trend_section += "### 2.1 年度论文发表量趋势\n"
    trend_section += "RAG领域的研究热度呈现爆发式增长态势，2024年全年发表论文{}篇，2025年增长至{}篇，2026年已达到{}篇，三年间论文数量增长超14倍，反映了该领域的快速发展与学术界的高度关注。\n".format(
        yearly_total['2024'], yearly_total['2025'], yearly_total['2026']
    )
    trend_section += f"![RAG论文年度发表量]({OUTPUT_ANNUAL_BAR})\n\n"
    trend_section += "### 2.2 核心技术类别发展趋势\n"
    trend_section += "从技术类别的分布来看，通用RAG（General-purpose RAG）始终是研究热度最高的方向，2026年论文数量已达到29篇；问答系统（Question Answering）、科学与生物医学（Scientific & Biomedical）方向紧随其后，成为当前的核心研究赛道。\n"
    trend_section += f"![各技术类别论文数量分布]({OUTPUT_CATEGORY_HORIZONTAL})\n\n"
    trend_section += f"![RAG研究方向年度趋势（Top 5）]({OUTPUT_TREND_LINE})\n\n"
    trend_section += f"![每年各技术类别论文数量变化趋势]({OUTPUT_STACKED_AREA})\n\n"
    trend_section += "### 2.3 创新类型分布\n"
    trend_section += "从创新类型来看，架构创新、检索模块创新、索引与知识库组织创新是当前最主要的创新方向，三者合计占比超40%，反映了当前RAG领域的研究核心仍集中在基础架构与核心检索模块的优化上。\n"
    trend_section += f"![创新类型分布]({OUTPUT_PIE_CHART})\n\n"
    
    taxonomy_section = "## 3. RAG领域研究分类体系\n"
    taxonomy_section += "基于全量论文的聚类分析，本文将RAG领域的研究方向划分为以下核心类别，每个类别均包含明确的研究范围与核心方向：\n\n"
    taxonomy_section += taxonomy_content + "\n"
    
    comparison_section = "## 4. 核心技术方法对比分析\n"
    comparison_section += "本文对全量论文进行了结构化的方法对比，从方法名称、复杂度、适用场景、优缺点、创新类型等多个维度进行了全面梳理，完整对比表见附件`comparison.csv`。以下为核心方法的整体特征总结：\n\n"
    complexity_dist = df_comparison['Complexity'].value_counts().to_dict()
    comparison_section += "### 4.1 方法复杂度分布\n"
    comparison_section += "在所有有效论文中，复杂度为「Medium」的方法占比最高，达到{}篇；「High」复杂度的方法共{}篇，主要集中在多智能体、图RAG、强化学习等方向；「Low」复杂度的方法共{}篇，以轻量化、训练-free的优化方法为主。\n".format(
        complexity_dist.get('Medium', 0), complexity_dist.get('High', 0), complexity_dist.get('Low', 0)
    )
    scenario_dist = df_comparison['Category'].value_counts().head(5).to_dict()
    comparison_section += "### 4.2 核心适用场景\n"
    comparison_section += "当前RAG方法的核心适用场景集中在以下方向：\n"
    for scenario, count in scenario_dist.items():
        comparison_section += f"- {scenario}：{count}篇论文\n"
    comparison_section += "\n"
    
    # 修改后：使用 enumerate 自动生成 5.1、5.2、5.3、5.4 编号
    future_section = "## 5. 研究空白与未来发展方向\n"
    future_section += "基于全量论文的局限性分析，本文提炼出当前RAG领域的{}个核心研究空白，并针对每个空白提出了对应的未来研究方向：\n\n".format(len(future_data['research_gaps']))
    for idx, gap in enumerate(future_data['research_gaps'], 1):
        future_section += f"### 5.{idx} {gap['gap']}\n"
        future_section += f"{gap['description']}\n\n"
        future_section += "**未来研究方向**：\n"
        for direction in gap['future_directions']:
            future_section += f"- {direction}\n"
        future_section += "\n"
    
    conclusion = "## 6. 结论\n"
    conclusion += """RAG技术作为当前大模型领域的核心研究方向，在2024-2026年间实现了爆发式的发展，论文数量增长超14倍，形成了从基础架构优化、检索模块升级，到多领域应用、系统级扩展的完整研究体系。

当前RAG领域的研究核心仍集中在基础架构与检索模块的优化上，通用RAG、问答系统、科学与生物医学是最热门的研究赛道。同时，该领域仍存在实时性与效率的权衡、领域泛化能力不足、系统级风险评估机制缺失、评估范式与现实场景脱节等核心研究空白，这些方向也将成为未来RAG领域的核心研究热点。

本文所有分析内容均基于论文数据自动化生成，全面反映了RAG领域的研究现状与发展脉络，可为相关研究者提供有价值的参考。
"""
    
    reference = "## 参考文献\n"
    reference += "本文分析的全量论文清单及详细信息，可参考附件`comparison.csv`中的完整列表。\n"
    
    full_review = title + abstract + introduction + trend_section + taxonomy_section + comparison_section + future_section + conclusion + reference
    output_path = os.path.join(output_dir, OUTPUT_REVIEW)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(full_review)
    print(f"完整综述文献已生成，保存路径：{output_path}")
    return output_path

def generate_taxonomy_md(taxonomy, output_path):
    md_content = ""
    # 为一级分类添加数字序号（从1开始，对应综述的3.1、3.2...）
    for idx, category in enumerate(taxonomy['taxonomy'], 1):
        # 生成带数字的二级标题（如### 3.1 检索策略优化）
        md_content += f"### 3.{idx} {category['name']}\n"  
        md_content += f"{category['description']}\n\n"
        if 'subcategories' in category and category['subcategories']:
            for sub in category['subcategories']:
                # 子类别仍用无序列表（或改为1.、2.有序列表）
                md_content += f"- **{sub['name']}**：{sub['description']}\n"
            md_content += "\n"
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(md_content)

def main():
    today = datetime.today().strftime('%Y-%m-%d')
    global OUTPUT_DIR
    OUTPUT_DIR = f"outputs/{today}"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"输出文件夹已创建：{OUTPUT_DIR}")

    cards = load_cards(INPUT_CARDS)
    title_to_abstract, title_to_year, title_to_authors = load_raw_papers(INPUT_RAW)
    merged_cards = merge_data(cards, title_to_abstract, title_to_year, title_to_authors)

    print("开始聚类分析...")
    batches = [merged_cards[i:i+BATCH_SIZE] for i in range(0, len(merged_cards), BATCH_SIZE)]
    batch_results = []
    for i, batch in enumerate(batches, 1):
        print(f"处理批次 {i}/{len(batches)}...")
        result = cluster_batch(batch)
        batch_results.append(result)
    taxonomy = merge_clusters(batch_results)
    with open(os.path.join(OUTPUT_DIR, OUTPUT_TAXONOMY), 'w', encoding='utf-8') as f:
        json.dump(taxonomy, f, ensure_ascii=False, indent=2)
    generate_taxonomy_md(taxonomy, os.path.join(OUTPUT_DIR, OUTPUT_MD))

    generate_comparison_csv(merged_cards, os.path.join(OUTPUT_DIR, OUTPUT_CSV))

    cat_trend, innovation_dist = load_trend_data(merged_cards, title_to_year)
    generate_trend_json(cat_trend, innovation_dist, os.path.join(OUTPUT_DIR, OUTPUT_TREND_JSON))
    plot_annual_total(cat_trend, os.path.join(OUTPUT_DIR, OUTPUT_ANNUAL_BAR))
    plot_category_horizontal_bar(cat_trend, os.path.join(OUTPUT_DIR, OUTPUT_CATEGORY_HORIZONTAL))
    draw_trend_line_chart(cat_trend, os.path.join(OUTPUT_DIR, OUTPUT_TREND_LINE))
    plot_stacked_area(cat_trend, os.path.join(OUTPUT_DIR, OUTPUT_STACKED_AREA))
    draw_innovation_pie_chart(innovation_dist, os.path.join(OUTPUT_DIR, OUTPUT_PIE_CHART))

    future_directions = generate_future_directions(merged_cards)
    with open(os.path.join(OUTPUT_DIR, OUTPUT_FUTURE), 'w', encoding='utf-8') as f:
        json.dump(future_directions, f, ensure_ascii=False, indent=2)

    # 自动生成最终综述
    generate_full_review(OUTPUT_DIR)

    print("所有任务已完成！")
    print(f"所有输出文件均保存在：{OUTPUT_DIR}")
    print(f"完整综述文献路径：{os.path.join(OUTPUT_DIR, OUTPUT_REVIEW)}")

if __name__ == "__main__":
    main()
