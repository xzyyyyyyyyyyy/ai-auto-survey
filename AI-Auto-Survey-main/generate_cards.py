import json
import os
import time
from openai import OpenAI
from dotenv import load_dotenv

# 1. 初始化配置
load_dotenv() 
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY") or os.getenv("AIHUBMIX_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL") or os.getenv("AIHUBMIX_BASE_URL") or "https://api.deepseek.com"
)
MODEL_NAME = os.getenv("DEEPSEEK_MODEL") or os.getenv("AIHUBMIX_MODEL") or "deepseek-v4-flash"

# 2. RAG 专项 Prompt (V5 最终修正版)
PROMPT_TEMPLATE = """你是一个专精于 RAG 领域的 AI 研究专家。请基于提供的论文多段内容，提取精准的结构化信息。

# 待分析内容：
【标题】: {title}
【摘要】: {abstract}
【引言(贡献段)】: {intro}
【结论(局限与展望)】: {conclusion}

# 任务要求：
请分析提供的 RAG 论文，提取 11 个核心字段并以 JSON 格式输出。

# 字段要求:
1. title: 论文标题
2. problem: 关注 RAG 的痛点 (30字内)
3. key_idea: 重点参考[引言]中的贡献说明，提取其核心想法 (30字内)
4. method: 识别具体的 RAG 策略 (30字内)
5. dataset_or_scenario: 数据集或应用场景
6. metrics: 评价指标 (若无则填 null)- 核心逻辑：作者宣称的“最高水平”或“性能提升”必然对应一个评价维度。
   - 提取方式：
     a) 优先提取具体缩写：如 ROUGE, BLEU, F1, EM, MRR 等。
     b) 若无缩写，提取评价对象：如 "检索准确率(Retrieval Accuracy)", "生成质量(Generation Quality)", "推理延迟(Latency)", "模型参数量"。
     c) 结合任务推断：RAG 任务通常评价的是 "答案准确性" 和 "检索相关性"。
     若论文不涉及实验（如纯理论或综述）且无任何评价线索，请填 null。

7. results_summary: 结果摘要
8. innovation_type: 必须为数组格式。从 [架构创新、检索模块创新、生成模块创新、索引与知识库组织创新、训练/微调范式创新、推理/解码策略创新、应用领域拓展创新、效率与可扩展性创新、鲁棒性与可靠性创新、多模态RAG创新、交互与Agent协同创新、测评与基准创新] 中选择，也可根据内容动态创建。
9. limitations: - 提取逻辑：
     a) 寻找显式限制
     b) 挖掘隐式权衡：若无显式说明，请基于技术方案进行合理分析。
        * 检索增强 -> 响应延迟问题、检索噪声问题。
        * 长文本 -> Token 消耗、推理成本。
        * 细分领域 -> 泛化能力、数据依赖。
     c) 格式：使用短句描述 (如: "对实时性要求高的场景存在延迟瓶颈" 或 "依赖高质量的人工标注数据")。
   若完全无法从技术逻辑或原文中找到线索，请填 null。
10. best_fit_category: 从以下选择：Time Series Analysis, Question Answering, Dialogue & Conversational AI, Code Generation, Text Summarization, Machine Translation, Multi-modal RAG, Tabular & Structured Data, Scientific & Biomedical, Legal & Financial, Recommendation Systems, Anomaly Detection, General-purpose RAG, Other.（要写明）
11. confidence_level: 必须是 0.0 到 1.0 之间的浮点数。若 limitations 是基于技术逻辑推断而非原文直述，请略微调低该值 (如 0.7)

# 约束:
- 只输出纯 JSON 对象，不要任何解释，不要包含 ```json 等 Markdown 标签。
- 必须基于原文，严禁虚构。
"""

def process_papers():
    input_file = 'data/papers_raw.json'
    output_file = 'data/paper_cards.jsonl'
    
    if not os.path.exists('data'): os.makedirs('data')

    # 3. 断点续传逻辑
    processed_titles = set()
    if os.path.exists(output_file):
        with open(output_file, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    processed_titles.add(json.loads(line.strip())['title'])
                except: continue

    # 4. 读取原始论文
    with open(input_file, 'r', encoding='utf-8') as f:
        papers = json.load(f)

    print(f"🚀 RAG v2 强化任务启动。总计: {len(papers)} 篇，跳过: {len(processed_titles)} 篇")

    # 5. 循环处理
    with open(output_file, 'a', encoding='utf-8') as f_out:
        for i, paper in enumerate(papers):
            title = paper.get('title')
            abstract = paper.get('abstract', "未提供摘要")
            intro = paper.get('introduction_last_paragraph', "未提供引言片段")
            conclusion = paper.get('conclusion_text', "未提供结论全文")
            
            if title in processed_titles: continue

            print(f"[{i+1}/{len(papers)}] 正在处理: {title[:30]}...")
            
            try:
                response = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[{"role": "user", "content": PROMPT_TEMPLATE.format(title=title, abstract=abstract, intro=intro, conclusion=conclusion)}],
                    temperature=0.1,
                    response_format={"type": "json_object"}
                )
                
                content = response.choices[0].message.content
                clean_str = content.replace('```json', '').replace('```', '').strip()
                card_dict = json.loads(clean_str)

                # --- 核心修正：置信度与字段格式保护 ---
                # 1. 强制置信度在 0.1 - 1.0 之间，修复 -1 问题
                try:
                    raw_conf = float(card_dict.get('confidence_level', 0.5))
                    card_dict['confidence_level'] = max(0.1, min(1.0, raw_conf))
                except:
                    card_dict['confidence_level'] = 0.5
                
                # 2. 确保 innovation_type 是列表
                if isinstance(card_dict.get('innovation_type'), str):
                    card_dict['innovation_type'] = [card_dict['innovation_type']]

                # 3. 压缩成单行 JSONL
                single_line_json = json.dumps(card_dict, ensure_ascii=False)
                f_out.write(single_line_json + "\n")
                f_out.flush() 
                print("   ✅ 成功")
                
            except Exception as e:
                print(f"   ❌ 失败: {e}")
            
            time.sleep(0.5) 

    print(f"\n🎉 任务完成！结果保存在: {output_file}")

if __name__ == "__main__":
    process_papers()
