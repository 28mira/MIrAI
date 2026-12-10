import { useEffect, useState } from "react";
import {
  Paper,
  Typography,
  Box,
  CircularProgress,
  Alert,
  Button
} from "@mui/material";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";


const WORD_MIME_TYPE =
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document";


const pageStyles = {
  fontFamily: 'Arial, Helvetica, sans-serif',
  fontSize: "0.95rem",
  lineHeight: 1.8,
  color: "#333333",
  textAlign: "left",
  overflowWrap: "anywhere",

  "& h1": {
    fontSize: "1.65rem",
    fontWeight: 700,
    color: "#172334",
    lineHeight: 1.3,
    mt: 4,
    mb: 2,
    pb: 1.5,
    borderBottom: "1px solid #dce1e7"
  },

  "& h1:first-child": {
    mt: 0
  },

  "& h2": {
    fontSize: "1.2rem",
    fontWeight: 600,
    color: "#24364b",
    lineHeight: 1.4,
    mt: 3.5,
    mb: 1.5
  },

  "& h3": {
    fontSize: "1.05rem",
    fontWeight: 600,
    color: "#34465b",
    mt: 2.5,
    mb: 1
  },

  "& h4, & h5, & h6": {
    fontSize: "0.95rem",
    fontWeight: 600,
    mt: 2,
    mb: 1
  },

  "& p": {
    mt: 0,
    mb: 1.5
  },

  "& strong": {
    fontWeight: 600,
    color: "#202b38"
  },

  "& ul, & ol": {
    pl: 3,
    mt: 1,
    mb: 2
  },

  "& li": {
    pl: 0.5,
    mb: 0.8
  },

  "& li p": {
    mb: 0.5
  },

  "& hr": {
    border: 0,
    borderTop: "1px solid #dce1e7",
    my: 3
  },

  "& table": {
    borderCollapse: "collapse",
    width: "100%",
    fontSize: "0.85rem",
    lineHeight: 1.6
  },

  "& th": {
    backgroundColor: "#eef1f5",
    fontWeight: 600,
    color: "#24364b",
    padding: "12px 14px",
    borderBottom: "2px solid #cdd5df",
    textAlign: "left"
  },

  "& td": {
    padding: "11px 14px",
    borderBottom: "1px solid #e1e5eb",
    verticalAlign: "top"
  },

  "& tbody tr:nth-of-type(even)": {
    backgroundColor: "#f8f9fb"
  },

  "& blockquote": {
    borderLeft: "3px solid #94a3b8",
    backgroundColor: "#f5f7fa",
    color: "#475569",
    px: 2,
    py: 1.5,
    my: 2,
    mx: 0
  },

  "& blockquote p": {
    mb: 0
  },

  "& code": {
    fontFamily: "Consolas, monospace",
    fontSize: "0.85rem",
    backgroundColor: "#f1f3f5",
    borderRadius: "4px",
    padding: "2px 5px"
  },

  "& pre": {
    backgroundColor: "#f1f3f5",
    borderRadius: "6px",
    p: 2,
    overflowX: "auto"
  },

  "& pre code": {
    padding: 0,
    backgroundColor: "transparent"
  },

  "& a": {
    color: "#345b87",
    textDecoration: "none"
  }
};


const components = {
  table: ({ node, ...props }) => (
    <Box
      sx={{
        overflowX: "auto",
        my: 2.5,
        border: "1px solid #e1e5eb",
        borderRadius: 1.5
      }}
    >
      <table {...props} />
    </Box>
  )
};


export default function DocumentView({ jobId }) {

  const [content, setContent] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState("");


  // Összefoglaló lekérése

  useEffect(() => {

    setDownloadError("");

    if (!jobId) {
      setContent("");
      setError("");
      setLoading(false);
      return;
    }

    let cancelled = false;

    setLoading(true);
    setError("");
    setContent("");

    fetch(`/api/v1/jobs/${jobId}/summary`, {
      method: "POST"
    })
      .then(async (response) => {

        const data = await response.json();

        if (!response.ok) {
          throw new Error(
            data.error || "Az összefoglalás sikertelen."
          );
        }

        return data;
      })
      .then((data) => {

        if (!cancelled) {
          setContent(data.summary);
        }
      })
      .catch((error) => {

        if (!cancelled) {
          setError(
            error.message || "Az összefoglalás sikertelen."
          );
        }
      })
      .finally(() => {

        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };

  }, [jobId]);


  // Elkészült összefoglaló letöltése

  const handleDownload = async () => {

    if (!jobId || !content || downloading) {
      return;
    }

    setDownloading(true);
    setDownloadError("");

    try {

      let fileHandle = null;

      // Mentési hely és fájlnév kiválasztása

      if (
        typeof window.showSaveFilePicker === "function"
      ) {

        fileHandle = await window.showSaveFilePicker({

          suggestedName: "Osszefoglalo.docx",

          types: [
            {
              description: "Microsoft Word dokumentum",
              accept: {
                [WORD_MIME_TYPE]: [".docx"]
              }
            }
          ]

        });

      }


      // Word-dokumentum lekérése a backendtől

      const response = await fetch(
        `/api/v1/jobs/${jobId}/download`
      );

      if (!response.ok) {

        const data = await response.json()
          .catch(() => ({}));

        throw new Error(
          data.error ||
          "Nem sikerült letölteni az összefoglalót."
        );

      }

      const blob = await response.blob();


      // Mentés a kiválasztott helyre

      if (fileHandle) {

        const writable =
          await fileHandle.createWritable();

        await writable.write(blob);

        await writable.close();

      } else {

        // Hagyományos böngészős letöltés,
        // ha a mentési ablak nem támogatott

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;
        link.download = "Osszefoglalo.docx";

        document.body.appendChild(link);

        link.click();

        link.remove();

        setTimeout(() => {
          URL.revokeObjectURL(url);
        }, 10000);

      }

    } catch (error) {

      // A mentési ablak bezárása nem számít hibának

      if (error.name !== "AbortError") {

        setDownloadError(
          error.message ||
          "Hiba történt a dokumentum letöltése során."
        );

      }

    } finally {

      setDownloading(false);

    }

  };


  return (
    <Paper
      elevation={0}
      sx={{
        flex: "1 1 480px",
        width: "100%",
        minWidth: 0,
        minHeight: 0,
        maxHeight: "calc(100vh - 48px)",
        display: "flex",
        flexDirection: "column",
        borderRadius: 4,
        border: "1px solid #e0e3e8",
        overflow: "hidden",
        bgcolor: "#ffffff"
      }}
    >

      {/* Fejléc */}

      <Box
        sx={{
          px: 3,
          py: 2,
          flexShrink: 0,
          borderBottom: "1px solid #e0e3e8",
          bgcolor: "#ffffff"
        }}
      >

        <Typography
          variant="h6"
          component="h2"
          sx={{
            fontWeight: 600,
            color: "#172334",
            textAlign: "left"
          }}
        >
          Összefoglaló
        </Typography>

        <Typography
          variant="body2"
          sx={{
            color: "#87909d",
            textAlign: "left",
            mt: 0.3
          }}
        >
          Dokumentum előnézete
        </Typography>

      </Box>


      {/* Görgethető dokumentumterület */}

      <Box
        sx={{
          bgcolor: "#eceef1",
          p: { xs: 2, sm: 3, md: 4 },
          overflowY: "auto",
          flex: 1,
          minHeight: 0,

          "&::-webkit-scrollbar": {
            width: "8px"
          },

          "&::-webkit-scrollbar-thumb": {
            backgroundColor: "#c5cad1",
            borderRadius: "8px"
          },

          "&::-webkit-scrollbar-track": {
            backgroundColor: "transparent"
          }
        }}
      >

        {/* Betöltés */}

        {loading && (
          <Box
            sx={{
              minHeight: 400,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              gap: 2
            }}
          >

            <CircularProgress
              size={38}
              thickness={3}
              sx={{ color: "#345b87" }}
            />

            <Typography
              sx={{
                fontWeight: 500,
                color: "#34465b"
              }}
            >
              Összefoglaló készítése...
            </Typography>

            <Typography
              variant="body2"
              sx={{
                color: "#87909d",
                textAlign: "center",
                maxWidth: 320
              }}
            >
              A rendszer feldolgozza a feltöltött
              dokumentumok tartalmát.
            </Typography>

          </Box>
        )}


        {/* Hibaüzenet */}

        {error && (
          <Alert
            severity="error"
            sx={{ borderRadius: 2 }}
          >
            {error}
          </Alert>
        )}


        {/* Üres állapot */}

        {!loading && !error && !content && (
          <Box
            sx={{
              minHeight: 400,
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              alignItems: "center",
              color: "#87909d",
              textAlign: "center"
            }}
          >

            <Typography
              sx={{
                fontWeight: 500,
                mb: 1
              }}
            >
              Még nincs elkészült összefoglaló.
            </Typography>

            <Typography variant="body2">
              Tölts fel dokumentumokat a feldolgozáshoz.
            </Typography>

          </Box>
        )}


        {/* Elkészült dokumentum */}

        {!loading && !error && content && (
          <Box
            sx={{
              bgcolor: "#ffffff",
              boxShadow: "0 2px 12px rgba(0, 0, 0, 0.06)",
              border: "1px solid #e1e5eb",
              borderRadius: 1,
              mx: "auto",
              maxWidth: 794,
              minHeight: 600,
              px: { xs: 3, sm: 5, md: 6 },
              py: { xs: 3, sm: 5 },
              boxSizing: "border-box",
              ...pageStyles
            }}
          >

            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={components}
            >
              {content}
            </ReactMarkdown>

          </Box>
        )}

      </Box>


      {/* Rögzített alsó letöltési sáv */}

      {!loading && !error && content && (

        <Box
          sx={{
            px: 3,
            py: 2,
            flexShrink: 0,
            bgcolor: "#ffffff",
            borderTop: "1px solid #e0e3e8"
          }}
        >

          {/* Letöltési hiba */}

          {downloadError && (

            <Alert
              severity="error"
              onClose={() => setDownloadError("")}
              sx={{
                mb: 2,
                borderRadius: 2
              }}
            >
              {downloadError}
            </Alert>

          )}


          {/* Letöltési gomb */}

          <Box
            sx={{
              display: "flex",
              justifyContent: "flex-end",
              alignItems: "center"
            }}
          >

            <Button
              variant="contained"
              onClick={handleDownload}
              disabled={downloading}
              sx={{
                bgcolor: "#345b87",
                color: "#ffffff",
                borderRadius: 2,
                textTransform: "none",
                fontWeight: 500,
                fontSize: "0.9rem",
                px: 3,
                py: 1.2,
                boxShadow: "none",

                "&:hover": {
                  bgcolor: "#28496f",
                  boxShadow: "none"
                },

                "&.Mui-disabled": {
                  bgcolor: "#dce1e7",
                  color: "#87909d"
                }
              }}
            >

              {downloading ? (

                <>
                  <CircularProgress
                    size={18}
                    thickness={4}
                    color="inherit"
                    sx={{ mr: 1.5 }}
                  />

                  Letöltés...

                </>

              ) : (

                "Letöltés Word formátumban"

              )}

            </Button>

          </Box>

        </Box>

      )}

    </Paper>
  );
}