FROM python:3.11-slim
WORKDIR /station
COPY texture_track texture_track
COPY fixtures fixtures
ENTRYPOINT ["python", "-B", "-m", "texture_track"]
CMD ["--archive", "/archive/shift.sqlite"]
