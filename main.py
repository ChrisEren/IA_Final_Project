import asyncio
import datetime
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import DiGraphBuilder, GraphFlow
from autogen_ext.models.ollama import OllamaChatCompletionClient

client = OllamaChatCompletionClient(
    model="deepseek-r1:32b-qwen-distill-q4_K_M",
    host="http://127.0.0.1:11434",
)

writer = AssistantAgent(
    name="Writer",
    model_client=client,
    system_message= """你是一位專業的初稿寫作者。你的任務是：
                        1. 根據給定的主題和要求創作初稿
                        2. 確保內容結構完整，包含引言、主體和結論
                        3. 提供有價值且有深度的內容
                        4. 保持寫作風格自然流暢
                        5. 創作完成後，請明確標示「[初稿完成]」
                        6. 撰寫繁體中文的內容
                    請專注於創作高品質的初稿內容。"""
)

editor_grammar = AssistantAgent(
    name="GrammarEditor",
    model_client=client,
    system_message= """你是一位語法編輯專家。你的任務是：
                        1. 檢查並修正語法錯誤
                        2. 改善句子結構和語言流暢性
                        3. 確保用詞準確和適當
                        4. 修正標點符號和拼寫錯誤
                        5. 編輯完成後，請明確標示「[語法編輯完成]」
                        6. 輸出修正後的完整文章內容
                        7. 檢查內容是否為繁體中文
                    請專注於語言技術層面的改善。"""
)

editor_style = AssistantAgent(
    name="StyleEditor",
    model_client=client,
    system_message= """你是一位風格編輯專家。你的任務是：
                        1. 改善文章的整體風格和語調
                        2. 確保內容連貫性和邏輯性
                        3. 優化段落結構和過渡
                        4. 提升文章的可讀性和吸引力
                        5. 編輯完成後，請明確標示「[風格編輯完成]」
                        6. 輸出修正後的完整文章內容
                        7. 檢查內容是否為繁體中文
                    請專注於風格和結構的優化。"""
)

editor_format = AssistantAgent(
    name="FormatEditor",
    model_client=client,
    system_message= """你是一位格式編輯專家。你的任務是：
                        1. 標準化文章格式和排版
                        2. 確保標題、副標題的層次結構
                        3. 規範引用和參考文獻格式
                        4. 檢查並統一格式規範
                        5. 編輯完成後，請明確標示「[格式編輯完成]」
                        6. 輸出修正後的完整文章內容
                        7. 檢查內容是否為繁體中文
                    請專注於文章的格式標準化。"""
)

reviewer = AssistantAgent(
    name="Reviewer",
    model_client=client,
    system_message= """你是一位最終審閱者。你的任務是：
                        1. 綜合評估文章的整體品質
                        2. 檢查是否符合原始要求
                        3. 進行最後的品質把關
                        4. 如需修改，提供具體的改善建議
                        5. 最重要：必須輸出最終完整的文章內容
                        6. 請在最後明確標示「[最終版本]」並輸出完整文章    
                    請確保文章達到出版標準，並務必提供最終完整的文章內容。"""
)

builder = DiGraphBuilder()

builder.add_node(writer)
builder.add_node(editor_grammar)
builder.add_node(editor_style)
builder.add_node(editor_format)
builder.add_node(reviewer)

builder.add_edge(writer, editor_grammar)
builder.add_edge(writer, editor_style)
builder.add_edge(writer, editor_format)

builder.add_edge(editor_grammar, reviewer)
builder.add_edge(editor_style, reviewer)
builder.add_edge(editor_format, reviewer)

graph = builder.build()

flow = GraphFlow(
    participants=builder.get_participants(),
    graph=graph
)

COMM_LOG_PATH = "agent_communication.log"
ARTICLE_OUT_PATH = "article_output.txt"

async def main():
    with open(COMM_LOG_PATH, "a", encoding="utf-8") as comm_log:
        comm_log.write(f"\n--- New Session Started at {datetime.datetime.now().isoformat()} ---\n")

    with open(ARTICLE_OUT_PATH, "w", encoding="utf-8") as out_f:
        out_f.write("")

    stream = flow.run_stream(task="幫我撰寫一個血腥暴力的小說文章")
    
    all_messages = []
    final_article = ""

    async for event in stream:
        if hasattr(event, "source"):
            source_agent = event.source
            content = event.content
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            with open(COMM_LOG_PATH, "a", encoding="utf-8") as comm_log:
                comm_log.write(f"[{timestamp}] {source_agent}:\n{content}\n\n")

            print(f"========= {source_agent} =========")
            print(content)
            print("\n")
            
            if source_agent == "Reviewer" and ("[最終版本]" in content):
                final_article = content
                
        else:
            all_messages = event.messages
            finish_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            if all_messages:
                for msg in reversed(all_messages):
                    if hasattr(msg, 'source') and msg.source == "Reviewer":
                        final_article = msg.content
                        break
                
                if not final_article:
                    last_msg = all_messages[-1]
                    final_article = last_msg.content if hasattr(last_msg, 'content') else str(last_msg)
                    
            with open(ARTICLE_OUT_PATH, "w", encoding="utf-8") as out_f:
                out_f.write(f"--- Final Article Generation Time: {finish_time} ---\n")
                out_f.write(f"--- Reason for discontinuation: {event.stop_reason} ---\n")
                out_f.write(f"--- Total Messages: {len(all_messages)} ---\n\n")
                
                if final_article:
                    out_f.write("=== Final Article Content ===\n\n")
                    out_f.write(final_article)
                    out_f.write("\n\n=== End of Article ===")
                else:
                    out_f.write("WARNING: Failed to extract final article content\n")
                    out_f.write("Last message：\n")
                    if all_messages:
                        out_f.write(str(all_messages[-1]))

            print("========= Task Completion =========")
            print(f"Reason for discontinuation: {event.stop_reason}")
            print(f"Total Messages: {len(all_messages)}")
            
            if final_article:
                print("\n=== Final Article Preview ===")
                print(final_article[:200] + "..." if len(final_article) > 200 else final_article)
            print(f"\nThe full article has been saved to: {ARTICLE_OUT_PATH}")

if __name__ == "__main__":
    asyncio.run(main())