FROM alpine:3.20

RUN apk add --no-cache ffmpeg

COPY --from=ghcr.io/nvidia/deepstream:9.2-samples-multiarch \
    /opt/nvidia/deepstream/deepstream/samples/streams/sample_720p.mp4 /sample_720p.mp4

CMD ["ffmpeg", "-re", "-stream_loop", "-1", "-i", "/sample_720p.mp4", "-c:v", "copy", "-an", "-f", "rtsp", "-rtsp_transport", "tcp", "rtsp://mediamtx:8554/traffic"]
