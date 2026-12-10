import { useRef, useState } from "react";
import {
  Paper,
  Typography,
  Box,
  Button,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  IconButton,
  Alert,
  LinearProgress,
  FormControl,
  FormLabel,
  RadioGroup,
  FormControlLabel,
  Radio,
} from "@mui/material";

import UploadFile from "@mui/icons-material/UploadFile";
import DeleteIcon from "@mui/icons-material/Delete";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutlined";


const MAX_FILE_MB = 25;


export default function UploadPanel({ onUploaded }) {

  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [result, setResult] = useState(null);
  const [job, setJob] = useState(null);

  // Alapértelmezett részletesség: 40%
  const [summaryLevel, setSummaryLevel] = useState("40");

  const inputRef = useRef(null);


  function addFiles(fileList) {

    const valid = [];
    const problems = [];

    for (const file of Array.from(fileList)) {

      if (file.size > MAX_FILE_MB * 1024 * 1024) {

        problems.push(
          `${file.name}: túl nagy (legfeljebb ${MAX_FILE_MB} MB).`
        );

      } else {

        valid.push(file);

      }

    }

    setFiles((prev) => [...prev, ...valid]);

    setResult(
      problems.length
        ? {
            type: "warning",
            text: problems.join(" ")
          }
        : null
    );

  }


  function handleSelect(event) {

    addFiles(event.target.files);

    event.target.value = "";

  }


  function handleDragOver(event) {

    event.preventDefault();

    if (!uploading) setDragging(true);

  }


  function handleDragLeave(event) {

    if (!event.currentTarget.contains(event.relatedTarget)) {
      setDragging(false);
    }

  }


  function handleDrop(event) {

    event.preventDefault();

    setDragging(false);

    if (!uploading) {
      addFiles(event.dataTransfer.files);
    }

  }


  function removeFile(index) {

    setFiles(
      (prev) => prev.filter((_, i) => i !== index)
    );

  }


  async function handleUpload() {

    const formData = new FormData();

    files.forEach(
      (file) => formData.append("files", file)
    );

    // A kiválasztott részletesség elküldése
    // a feltöltött fájlokkal együtt.

    formData.append("summary_level", summaryLevel);

    setUploading(true);
    setResult(null);
    setJob(null);

    try {

      const response = await fetch("/api/v1/jobs", {
        method: "POST",
        body: formData,
      });

      const data = await response.json()
        .catch(() => null);

      if (!response.ok) {

        throw new Error(
          data?.error || "A feltöltés nem sikerült."
        );

      }

      setFiles([]);
      setJob(data);

      onUploaded?.(data);

      setResult({
        type: "success",
        text: "Sikeres feltöltés!"
      });

    } catch (error) {

      setResult({
        type: "error",
        text: error.message
      });

    } finally {

      setUploading(false);

    }

  }


  return (

    <Paper
      sx={{
        width: "100%",
        boxSizing: "border-box",
        p: 3,
        borderRadius: 5
      }}
    >

      <Typography
        variant="h5"
        component="h2"
        sx={{
          color: "#000000",
          textAlign: "center"
        }}
        gutterBottom
      >
        MIrAI
      </Typography>


      {/* Fájlfeltöltés */}

      <Box
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        sx={{
          p: 4,
          textAlign: "center",
          border: "2px dashed",
          borderColor: dragging
            ? "primary.main"
            : "divider",
          bgcolor: dragging
            ? "action.hover"
            : "transparent",
          borderRadius: 2,
        }}
      >

        <UploadFile
          color="primary"
          sx={{
            fontSize: 48,
            minHeight: 120,
            maxHeight: 120
          }}
        />

        <Typography>

          {dragging
            ? "Engedd el a fájlokat"
            : "Húzd ide a fájlokat"}

        </Typography>

        <Typography
          variant="body2"
          color="text.secondary"
          sx={{ mb: 2 }}
        >
          vagy
        </Typography>

        <Button
          variant="outlined"
          onClick={() => inputRef.current.click()}
          disabled={uploading}
        >
          Fájlok tallózása
        </Button>

        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          onChange={handleSelect}
          disabled={uploading}
        />

      </Box>


      {/* Kiválasztott fájlok */}

      {files.length > 0 && (

        <List dense>

          {files.map((file, index) => (

            <ListItem
              key={file.name + index}
              secondaryAction={

                <IconButton
                  edge="end"
                  aria-label={`${file.name} eltávolítása`}
                  onClick={() => removeFile(index)}
                  disabled={uploading}
                >
                  <DeleteIcon />
                </IconButton>

              }
            >

              <ListItemText
                primary={file.name}
                secondary={
                  `${(file.size / 1024 / 1024).toFixed(1)} MB`
                }
              />

            </ListItem>

          ))}

        </List>

      )}


      {/* Összefoglaló részletessége */}

      <FormControl
        component="fieldset"
        disabled={uploading}
        sx={{
          mt: 3,
          width: "100%",
          border: "1px solid #e0e3e8",
          borderRadius: 2,
          p: 2,
          boxSizing: "border-box"
        }}
      >

        <FormLabel
          id="summary-level-label"
          sx={{
            color: "#24364b",
            fontWeight: 600,

            "&.Mui-focused": {
              color: "#24364b"
            }
          }}
        >
          Összefoglaló részletessége
        </FormLabel>

        <Typography
          variant="body2"
          sx={{
            color: "#87909d",
            mt: 0.5,
            mb: 1
          }}
        >
          Az eredeti dokumentumok terjedelméhez viszonyítva.
        </Typography>

        <RadioGroup
          aria-labelledby="summary-level-label"
          name="summary-level"
          value={summaryLevel}
          onChange={(event) =>
            setSummaryLevel(event.target.value)
          }
        >

          <FormControlLabel
            value="20"
            control={
              <Radio
                sx={{
                  "&.Mui-checked": {
                    color: "#345b87"
                  }
                }}
              />
            }
            label={

              <Box>

                <Typography
                  sx={{
                    fontSize: "0.95rem",
                    fontWeight: 500
                  }}
                >
                  Tömör (20%)
                </Typography>

              </Box>

            }
            sx={{ my: 0.5 }}
          />

          <FormControlLabel
            value="40"
            control={
              <Radio
                sx={{
                  "&.Mui-checked": {
                    color: "#345b87"
                  }
                }}
              />
            }
            label={

              <Box>

                <Typography
                  sx={{
                    fontSize: "0.95rem",
                    fontWeight: 500
                  }}
                >
                  Általános (40%)
                </Typography>

              </Box>

            }
            sx={{ my: 0.5 }}
          />

          <FormControlLabel
            value="60"
            control={
              <Radio
                sx={{
                  "&.Mui-checked": {
                    color: "#345b87"
                  }
                }}
              />
            }
            label={

              <Box>

                <Typography
                  sx={{
                    fontSize: "0.95rem",
                    fontWeight: 500
                  }}
                >
                  Részletes (60%)
                </Typography>

              </Box>

            }
            sx={{ my: 0.5 }}
          />

        </RadioGroup>

      </FormControl>


      {/* Feldolgozás indítása */}

      {uploading && (
        <LinearProgress sx={{ mt: 2 }} />
      )}

      <Button
        variant="contained"
        onClick={handleUpload}
        disabled={files.length === 0 || uploading}
        sx={{ mt: 2 }}
      >
        {uploading
          ? "Feltöltés…"
          : "Feldolgozás indítása"}
      </Button>


      {/* Eredményüzenet */}

      {result && (

        <Alert
          severity={result.type}
          sx={{ mt: 2 }}
        >
          {result.text}
        </Alert>

      )}


      {/* Szövegkinyerés eredménye */}

      {job && (

        <Box sx={{ mt: 3 }}>

          <Typography
            variant="subtitle1"
            component="h3"
            gutterBottom
          >
            Szövegkinyerés eredménye
          </Typography>

          <List dense>

            {job.files.map((f) => (

              <ListItem key={f.stored}>

                <ListItemIcon sx={{ minWidth: 36 }}>

                  {f.status === "ok" ? (

                    <CheckCircleIcon color="success" />

                  ) : (

                    <ErrorOutlineIcon color="error" />

                  )}

                </ListItemIcon>

                <ListItemText
                  primary={f.name}
                  secondary={
                    f.status === "ok"
                      ? `${f.chars.toLocaleString("hu-HU")} karakter kinyerve`
                      : f.error
                  }
                />

              </ListItem>

            ))}

          </List>

          {job.skipped.length > 0 && (

            <Alert severity="warning" sx={{ mt: 1 }}>

              Kihagyott fájlok:{" "}

              {job.skipped
                .map((s) => `${s.name} (${s.reason})`)
                .join(", ")}

            </Alert>

          )}

        </Box>

      )}

    </Paper>

  );

}