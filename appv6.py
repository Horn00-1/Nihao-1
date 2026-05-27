import os
import httpx
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
from openai import OpenAI
import asyncio

# ---------- 配置 ----------
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
if not DEEPSEEK_API_KEY:
    raise RuntimeError("请设置环境变量 DEEPSEEK_API_KEY")

MODELSCOPE_API_KEY = os.getenv("MODELSCOPE_API_KEY")
if not MODELSCOPE_API_KEY:
    print("⚠️ 警告：未设置 MODELSCOPE_API_KEY，图片生成功能将不可用")

DAILY_HOT_API_BASE = os.getenv("DAILY_HOT_API_BASE", "http://localhost:6688")

PLATFORM_MAP = {
    "微博": "weibo", "知乎": "zhihu", "百度": "baidu",
    "B站": "bilibili", "抖音": "douyin", "头条": "toutiao",
    "36氪": "36kr", "虎扑": "hupu",
}

app = FastAPI(title="HotVideo Forge")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ---------- LLM ----------
llm = ChatOpenAI(
    model="deepseek-chat",
    temperature=0.8,
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com/v1",
)

# 魔搭客户端
modelscope_client = None
if MODELSCOPE_API_KEY:
    modelscope_client = OpenAI(
        api_key=MODELSCOPE_API_KEY,
        base_url="https://api-inference.modelscope.cn/v1"
    )

# ---------- Pydantic 模型 ----------
class CopywritingOutput(BaseModel):
    title: str
    body: str
    tags: List[str]

class Scene(BaseModel):
    scene_id: int
    start: int
    end: int
    narration: str
    visual: str

class ScriptOutput(BaseModel):
    scenes: List[Scene]

class ContentRequest(BaseModel):
    hot_title: str
    hot_summary: str = ""
    platform: str = "抖音"

class ContentResponse(BaseModel):
    copywriting: CopywritingOutput
    script: ScriptOutput

class ImageGenRequest(BaseModel):
    prompt: str
    size: str = "1024x1024"
    n: int = 1

class ImageGenResponse(BaseModel):
    url: str
    revised_prompt: Optional[str] = None

class RefineRequest(BaseModel):
    current_json: str
    instruction: str
    type: str = "copywriting"

# ---------- Parser & Chains ----------
copywriting_parser = PydanticOutputParser(pydantic_object=CopywritingOutput)
script_parser = PydanticOutputParser(pydantic_object=ScriptOutput)

copywriting_prompt = ChatPromptTemplate.from_messages([
    ("system", "你是短视频文案专家。输出JSON格式：title, body, tags。"),
    ("human", "热点标题：{hot_title}\n摘要：{hot_summary}\n平台：{platform}\n{format_instructions}")
])
script_prompt = ChatPromptTemplate.from_messages([
    ("system", "你是短视频导演。根据文案生成分镜脚本，输出JSON：scenes数组，每个scene包含scene_id, start, end, narration, visual。"),
    ("human", "文案：{copywriting}\n{format_instructions}")
])
refine_cw_prompt = ChatPromptTemplate.from_messages([
    ("system", "修改文案，保持原JSON结构。指令：{instruction}\n原文案：{current_copywriting}\n{format_instructions}"),
])
refine_sc_prompt = ChatPromptTemplate.from_messages([
    ("system", "修改脚本，保持原JSON结构。指令：{instruction}\n原脚本：{current_script}\n{format_instructions}"),
])

copywriting_chain = copywriting_prompt | llm | copywriting_parser
script_chain = script_prompt | llm | script_parser
refine_cw_chain = refine_cw_prompt | llm | copywriting_parser
refine_sc_chain = refine_sc_prompt | llm | script_parser

# ---------- API 路由 ----------
@app.get("/api/platforms")
async def get_platforms():
    return [{"name": k, "key": v} for k, v in PLATFORM_MAP.items()]

@app.get("/api/hot-news")
async def get_hot_news(platform_keys: Optional[str] = "weibo", limit: int = 10):
    keys = [k.strip() for k in platform_keys.split(",") if k.strip() in PLATFORM_MAP.values()]
    all_items = []
    async with httpx.AsyncClient() as client:
        for key in keys:
            try:
                url = f"{DAILY_HOT_API_BASE}/{key}"
                resp = await client.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    for rank, item in enumerate(data.get("data", [])):
                        all_items.append({
                            "title": item.get("title", ""),
                            "heat": len(data["data"]) - rank,
                            "summary": item.get("desc", ""),
                            "platform": key,
                            "url": item.get("url", "")
                        })
            except Exception as e:
                print(f"获取{key}热点失败: {e}")
    all_items.sort(key=lambda x: x["heat"], reverse=True)
    return all_items[:limit]

@app.post("/api/generate-content", response_model=ContentResponse)
async def generate_content(req: ContentRequest):
    copywriting = await copywriting_chain.ainvoke({
        "hot_title": req.hot_title,
        "hot_summary": req.hot_summary,
        "platform": req.platform,
        "format_instructions": copywriting_parser.get_format_instructions(),
    })
    script = await script_chain.ainvoke({
        "copywriting": copywriting.json(),
        "format_instructions": script_parser.get_format_instructions(),
    })
    return ContentResponse(copywriting=copywriting, script=script)


@app.post("/api/generate-image", response_model=ImageGenResponse)
async def generate_image(req: ImageGenRequest):
    if not MODELSCOPE_API_KEY:
        raise HTTPException(status_code=501, detail="未配置 MODELSCOPE_API_KEY，无法生成图片")

    # 魔搭文生图异步任务接口
    base_url = "https://api-inference.modelscope.cn/v1"
    submit_url = f"{base_url}/images/generations"
    headers = {
        "Authorization": f"Bearer {MODELSCOPE_API_KEY}",
        "Content-Type": "application/json",
        "X-ModelScope-Async-Mode": "true",  # 必须设置，启用异步模式
    }

    # 构建请求体
    # Z-Image 模型暂不支持直接传入尺寸参数，建议在 prompt 中加以描述 (如: "一只猫，16:9")
    payload = {
        "model": "Tongyi-MAI/Z-Image-Turbo",  # 官方示例中常使用此模型
        "prompt": req.prompt,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            # 1. 提交异步任务
            resp = await client.post(submit_url, json=payload, headers=headers)
            if resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail=f"提交任务失败: {resp.text}")

            task_data = resp.json()
            task_id = task_data.get("task_id")   # 返回任务ID
            if not task_id:
                raise HTTPException(status_code=500, detail="未获取到任务ID")

            # 2. 轮询任务状态
            poll_interval = 2   # 初始查询间隔2秒
            max_attempts = 30   # 最多查询30次，总超时约60秒
            base_wait_time = 2

            for attempt in range(max_attempts):
                await asyncio.sleep(poll_interval)

                status_url = f"{base_url}/tasks/{task_id}"
                status_headers = {
                    "Authorization": f"Bearer {MODELSCOPE_API_KEY}",
                    "X-ModelScope-Task-Type": "image_generation",
                }
                status_resp = await client.get(status_url, headers=status_headers)
                if status_resp.status_code != 200:
                    continue

                status_data = status_resp.json()
                task_status = status_data.get("task_status")

                if task_status == "SUCCEED":
                    output_images = status_data.get("output_images", [])
                    if not output_images:
                        raise HTTPException(status_code=500, detail="任务成功但未返回图片URL")
                    # 返回第一张图片的URL
                    image_url = output_images[0]
                    return ImageGenResponse(url=image_url, revised_prompt=req.prompt)

                elif task_status == "FAILED":
                    error_msg = status_data.get("message", "未知错误")
                    raise HTTPException(status_code=500, detail=f"图片生成失败: {error_msg}")

                # 其他状态（PENDING, RUNNING...）继续轮询

            # 轮询超时
            raise HTTPException(status_code=504, detail="图片生成超时，请稍后重试")

        except HTTPException:
            raise
        except Exception as e:
            error_msg = str(e)
            if "401" in error_msg or "Unauthorized" in error_msg:
                raise HTTPException(401, "API Key无效或未绑定阿里云账号")
            if "429" in error_msg:
                raise HTTPException(429, "今日免费额度已用完")
            raise HTTPException(500, f"图片生成失败: {error_msg}")

@app.post("/api/refine")
async def refine_content(req: RefineRequest):
    if req.type == "copywriting":
        refined = await refine_cw_chain.ainvoke({
            "current_copywriting": req.current_json,
            "instruction": req.instruction,
            "format_instructions": copywriting_parser.get_format_instructions(),
        })
        return refined.dict()
    elif req.type == "script":
        refined = await refine_sc_chain.ainvoke({
            "current_script": req.current_json,
            "instruction": req.instruction,
            "format_instructions": script_parser.get_format_instructions(),
        })
        return refined.dict()
    else:
        raise HTTPException(400, "type 必须是 copywriting 或 script")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)