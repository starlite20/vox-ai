// vox.ai STT bridge
//
// Wraps the `transcribe-rs` crate (Parakeet TDT 0.6B, int8 ONNX, CPU-only) behind a
// tiny CLI so the Python backend can call it without dragging PyTorch/NeMo into Python.
//
// Two modes:
//   1. One-shot (the P0 spike):   stt-bridge <model_dir> <wav_path>
//        Loads the model, transcribes one WAV, prints {"text": "..."} to stdout.
//        Prints load/transcribe timings + realtime speedup to stderr so we can verify
//        CPU throughput.
//
//   2. Server (used by P1 backend): stt-bridge <model_dir> --serve
//        Loads the model ONCE, then reads one WAV file path per line from stdin and
//        prints one {"text": "..."} JSON line to stdout per request. This is the path
//        the Python backend uses per utterance so the model-load cost is paid only once.
//
// Audio requirements (from transcribe-rs): WAV, 16 kHz, 16-bit, mono.
// Contract with the backend: WAV path in (stdin line) -> {"text": "..."} JSON line out.

use std::io::{self, BufRead, Write};
use std::path::PathBuf;
use std::time::Instant;

use anyhow::{Context, Result};
use transcribe_rs::onnx::parakeet::ParakeetModel;
use transcribe_rs::{SpeechModel, TranscribeOptions};

fn transcribe_one(model: &mut ParakeetModel, wav_path: &str) -> Result<String> {
    let samples = transcribe_rs::audio::read_wav_samples(&PathBuf::from(wav_path))
        .with_context(|| format!("failed to read WAV: {wav_path}"))?;
    // Parakeet's mel-spectrogram windowing attenuates the edges of the clip and will
    // drop the final word on short utterances. For vox.ai the last word IS the command
    // ("press the letter A" -> "A"), so we MUST pad silence. Leading defaults to the
    // engine's 250 ms; add generous trailing padding so the final token survives.
    let opts = TranscribeOptions {
        trailing_silence_ms: Some(400),
        ..Default::default()
    };
    let result = model
        .transcribe(&samples, &opts)
        .with_context(|| format!("transcription failed for: {wav_path}"))?;
    Ok(result.text)
}

fn emit(text: &str) -> Result<()> {
    let line = serde_json::json!({ "text": text }).to_string();
    let stdout = io::stdout();
    let mut h = stdout.lock();
    writeln!(h, "{line}")?;
    h.flush()?;
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage:");
        eprintln!("  {} <model_dir> <wav_path>     # one-shot", args[0]);
        eprintln!("  {} <model_dir> --serve        # persistent, WAV paths on stdin", args[0]);
        std::process::exit(2);
    }
    let model_dir = PathBuf::from(&args[1]);
    let mode = &args[2];

    let t0 = Instant::now();
    let mut model = ParakeetModel::load(&model_dir, &transcribe_rs::onnx::Quantization::Int8)
        .with_context(|| format!("failed to load model from {}", model_dir.display()))?;
    eprintln!("[stt-bridge] model loaded in {:.2}s", t0.elapsed().as_secs_f64());

    if mode == "--serve" {
        // Signal readiness so the backend can wait for it before sending work.
        eprintln!("[stt-bridge] ready");
        let stdin = io::stdin();
        for line in stdin.lock().lines() {
            let path = line?;
            let path = path.trim();
            if path.is_empty() {
                continue;
            }
            match transcribe_one(&mut model, path) {
                Ok(text) => emit(&text)?,
                Err(e) => {
                    eprintln!("[stt-bridge] error: {e:#}");
                    emit("")?; // keep the stream in lockstep: one line in -> one line out
                }
            }
        }
    } else {
        // one-shot mode: args[2] is a WAV path
        let t1 = Instant::now();
        let text = transcribe_one(&mut model, mode)?;
        eprintln!(
            "[stt-bridge] transcribed in {:.2}s",
            t1.elapsed().as_secs_f64()
        );
        emit(&text)?;
    }
    Ok(())
}
