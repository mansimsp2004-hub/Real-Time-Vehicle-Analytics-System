import { useEffect, useRef, useState } from "react";
import Hls from "hls.js";

export default function HlsPlayer({ url }) {
  const videoRef = useRef(null);
  const [status, setStatus] = useState("connecting");

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !url) return;

    let hls;
    setStatus("connecting");

    if (Hls.isSupported()) {
      hls = new Hls({ lowLatencyMode: true });
      hls.loadSource(url);
      hls.attachMedia(video);

      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        setStatus("playing");
        video.play().catch(() => {});
      });

      hls.on(Hls.Events.ERROR, (_, data) => {
        if (data.fatal) {
          setStatus("offline");
        }
      });
    } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
      video.src = url;
      video.addEventListener("loadedmetadata", () => {
        setStatus("playing");
        video.play().catch(() => {});
      });
    } else {
      setStatus("unsupported");
    }

    return () => {
      if (hls) {
        hls.destroy();
      }
    };
  }, [url]);

  return (
    <div className="video-wrapper">
      <video ref={videoRef} controls muted autoPlay playsInline className="video-element" />
      {status !== "playing" && (
        <div className="video-overlay">
          {status === "connecting" && "Connecting to HLS stream..."}
          {status === "offline" && `Stream offline (${url})`}
          {status === "unsupported" && "HLS is not supported in this browser."}
        </div>
      )}
    </div>
  );
}
