from langchain_postgres import PGEngine, PGVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_siliconflow.embeddings import SiliconFlowEmbeddings
from langchain_core.documents import Document
from pydantic import BaseModel, Field
from typing import List
import asyncio
from openai import AuthenticationError
from app.config import settings

class DocumentMetadata(BaseModel):
    source: str = Field(..., description="来源")
    note_id: str = Field(..., description="笔记ID")
    subjects: List[str] = Field(..., min_length=1, description="学科列表")

class VectorStoreManager:
    def __init__(
        self,
        user=None,
        password=None,
        host=None,
        port=None,
        database=None,
        table_name=None,
        vector_size=None,
        model_name=None
    ):
        self.user = user or settings.postgres_user
        self.password = password or settings.postgres_password
        self.host = host or settings.postgres_host
        self.port = port or settings.postgres_port
        self.database = database or settings.postgres_db
        self.table_name = table_name or settings.table_name
        self.vector_size = vector_size or settings.vector_size
        model_name = model_name or settings.embedding_model_name

        # 初始化嵌入模型（显式传递密钥与 base_url，避免读取到错误环境变量）
        raw_sf_key = settings.siliconflow_api_key or settings.api_key
        sf_key = self._normalize_secret(raw_sf_key)
        sf_base_url = (settings.siliconflow_base_url or "https://api.siliconflow.cn/v1/").strip()

        if not sf_key:
            raise ValueError(
                "缺少 SiliconFlow API Key：请在 .env 中设置 SILICONFLOW_API_KEY（或 API_KEY）。"
            )

        self.embeddings = SiliconFlowEmbeddings(
            model=model_name,
            siliconflow_api_key=sf_key,
            base_url=sf_base_url,
        )
        
        # 连接字符串
        self.connection_string = (
            f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}"
            f":{self.port}/{self.database}"
        )
        
        self.engine = PGEngine.from_connection_string(self.connection_string)
        self.store = None

    @staticmethod
    def _normalize_secret(secret: str | None) -> str:
        """清洗密钥，去掉常见的空白和包裹引号。"""
        if not secret:
            return ""
        return secret.strip().strip('"').strip("'")

    async def init_table(self):
        """
        显式检查表是否存在，如果不存在则初始化。
        """
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import create_async_engine
        
        # 使用连接字符串创建一个临时的异步引擎用于结构检查
        temp_engine = create_async_engine(self.connection_string)
        
        async with temp_engine.connect() as conn:
            # 检查表是否存在
            query = text(
                f"SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = '{self.table_name}');"
            )
            result = await conn.execute(query)
            exists = result.scalar()
            
            if not exists:
                print(f"表 {self.table_name} 不存在，正在创建...")
                await self.engine.ainit_vectorstore_table(
                    table_name=self.table_name,
                    vector_size=self.vector_size,
                    metadata_columns=[
                        {"name": "source", "data_type": "text", "nullable": False},
                        {"name": "note_id", "data_type": "text", "nullable": False},
                        {"name": "subjects", "data_type": "text", "nullable": False},
                    ],
                )
                
                rename_query = text(f'ALTER TABLE "{self.table_name}" RENAME COLUMN "langchain_id" TO "_id";')
                await conn.execute(rename_query)
                await conn.commit()
                print(f"成功创建并配置表: {self.table_name}")
            else:
                print(f"提示: 表 {self.table_name} 已存在。")
        
        await temp_engine.dispose()

    async def init_store(self):
        """
        连接到向量表，初始化 Store 实例。
        """
        # 确保表已按预期结构存在
        await self.init_table()

        self.store = await PGVectorStore.create(
            engine=self.engine,
            table_name=self.table_name,
            embedding_service=self.embeddings,
            id_column="_id",
            content_column="content",
            metadata_columns=["source", "note_id", "subjects"],
        )
        return self.store

    async def add_documents(self, documents: list[Document]):
        """将文档添加到向量数据库，带元数据强制校验"""
        validated_docs = []
        for doc in documents:
            try:
                # 校验 metadata 是否符合 DocumentMetadata 模型
                clean_metadata = DocumentMetadata(**doc.metadata).model_dump()
                # 针对多学科，将其转换为逗号分隔的字符串存储在 text 列中以适配过滤逻辑
                if "subjects" in clean_metadata:
                    clean_metadata["subjects"] = ",".join(clean_metadata["subjects"])

                validated_docs.append(Document(
                    page_content=doc.page_content,
                    metadata=clean_metadata
                ))
            except Exception as e:
                print(f"文档元数据校验失败: {e}")
                raise ValueError(f"Metadata validation failed: {e}")

        if not self.store:
            await self.init_store()
        try:
            await self.store.aadd_documents(validated_docs)
        except AuthenticationError as e:
            raise RuntimeError(
                "向量嵌入鉴权失败：SILICONFLOW_API_KEY 无效，或与 SILICONFLOW_BASE_URL 不匹配。"
            ) from e
        print(f"成功添加 {len(validated_docs)} 条文档到向量库")

    async def search(self, query: str, k: int = 4, subjects: list = None):
        """搜索相似文档，支持学科过滤"""
        if not self.store:
            await self.init_store()
        
        filter_dict = {}
        if subjects:
            # 使用 $like 进行模糊匹配以支持逗号分隔的字符串
            # 这种方式简单有效，可以匹配包含指定学科的记录
            filter_dict = {"subjects": {"$like": f"%{subjects[0]}%"}}
            
        print(f"执行搜索，过滤条件: {filter_dict}")
        results = await self.store.asimilarity_search(query, k=k, filter=filter_dict)
        return results

    @staticmethod
    def get_splitter(chunk_size=1024, chunk_overlap=128):
        """获取默认的文本分割器"""
        return RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            add_start_index=True,
            separators=["\n\n", "\n", "。", "！", "？", " ", ""]
        )

if __name__ == "__main__":
    async def main():
        manager = VectorStoreManager()
        
        # 测试数据
        test_docs = [
            Document(
                page_content="封装成类可以使代码更具可维护性和复用性。",
                metadata={
                    "source": "manual", 
                    "note_id": 101, 
                    "subjects": ["coding", "architecture"]
                }
            )
        ]
        
        await manager.add_documents(test_docs)
        
        results = await manager.search("如何提高代码维护性？", subjects=["coding"])
        print(f"搜索结果数量: {len(results)}")
        for res in results:
            print(f"匹配内容: {res.page_content} (来源: {res.metadata.get('source')},note_id:{res.metadata.get('note_id')},学科:{res.metadata.get('subjects')})")

    asyncio.run(main())
