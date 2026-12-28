FROM python:3.13-slim
RUN useradd --create-home app
WORKDIR /app
COPY --chown=app:app . .
RUN mkdir -p /app/var && chown -R app:app /app
USER app
ENV HOST=0.0.0.0 PORT=8765
EXPOSE 8765
HEALTHCHECK CMD python -c "import os,urllib.request;urllib.request.urlopen('http://localhost:'+os.environ['PORT']+'/api/health',timeout=3)"
CMD ["python","server.py"]

