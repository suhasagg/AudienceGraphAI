FROM python:3.12-slim
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 app && mkdir /data && chown app /data
COPY audiencegraph ./audiencegraph
COPY web ./web
USER app
ENV DATABASE_PATH=/data/audiencegraph.db WORKFLOW_ENGINE=langgraph
EXPOSE 8000
CMD ["uvicorn","audiencegraph.api:create_app","--factory","--host","0.0.0.0","--port","8000"]
