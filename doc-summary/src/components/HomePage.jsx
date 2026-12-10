import { useState } from "react";
import { Box } from "@mui/material";
import UploadPanel from "./UploadPanel";
import DocumentView from "./DocumentumView";

export default function HomePage() {
  const [jobId, setJobId] = useState(null);

  return (
    <Box
      sx={{
        display: "grid",
        gridTemplateColumns: jobId
          ? { xs: "1fr", md: "minmax(380px, 560px) minmax(0, 1fr)" }
          : "minmax(0, 600px)",
        justifyContent: "center", // egy oszlopnál ez teszi középre
        gap: 3,
        alignItems: "start",
        width: "100%",
        maxWidth: 1400,
        mx: "auto",
        p: 3,
        boxSizing: "border-box",
      }}
    >
      <UploadPanel onUploaded={(job) => setJobId(job.id)} />
      {jobId && <DocumentView jobId={jobId} />}
    </Box>
  );
}