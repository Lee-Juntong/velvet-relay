FROM python:3.13-slim
WORKDIR /app
COPY board.py teams.py worker.py node.py relay.py video.py project.py install.py team.html phone.html packages.py bridges.py creator.py transfer.py ./
RUN mkdir /data && chown 10001 /data
USER 10001
ENV VELVET_HOME=/data PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 7799
ENTRYPOINT ["python", "/app/relay.py"]
CMD ["serve", "0.0.0.0", "7799"]
