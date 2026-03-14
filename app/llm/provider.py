from langchain_openai import ChatOpenAI
from langchain.chat_models import init_chat_model
from app.config import settings
import os

try:
    # 优先使用配置中的通用模型
    api_key = settings.api_key or os.getenv('OPENAI_API_KEY')
    
    if api_key and settings.model_name:
        model = ChatOpenAI(
            model=settings.model_name,
            api_key=api_key,
            base_url=settings.base_url,
        )
    else:
        raise ValueError("Missing model_name or api_key in config")
        
except Exception as e:
    print(f'💀---调用自定义模型失败: {e}---')
    print('🔄---尝试回退到 DeepSeek 模型---')
    
    # 回退到 DeepSeek
    if settings.deepseek_api_key:
        os.environ["DEEPSEEK_API_KEY"] = settings.deepseek_api_key
        
    model = init_chat_model("deepseek-chat", model_provider="deepseek")

if __name__ == '__main__':
    for chunk in model.stream("Why do parrots have colorful feathers?"):
        print(chunk.text, end=" ", flush=True)
