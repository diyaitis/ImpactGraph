FROM python:3.12-slim
WORKDIR /app
COPY impactgraph ./impactgraph
COPY static ./static
COPY examples ./examples
RUN useradd --create-home impact
USER impact
ENV HOST=0.0.0.0 PORT=8080 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python", "-m", "impactgraph.server"]
