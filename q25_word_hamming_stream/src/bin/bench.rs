//! 打印字流汉明统计的吞吐指标。
use std::time::Instant;

use q25_word_hamming_stream::scan_words;

fn payload_of(seed: u64, words: usize) -> Vec<u8> {
    let mut state = seed | 1;
    let mut out = Vec::with_capacity(words * 8);
    for _ in 0..words {
        state = state
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        out.extend_from_slice(&state.to_le_bytes());
    }
    out
}

fn main() {
    let n = 8_000_000usize;
    let payload = payload_of(0x1234_5678, n / 8);
    let mut data = Vec::with_capacity(payload.len() + 8);
    data.extend_from_slice(&(payload.len() as u32).to_le_bytes());
    let mut sum: u64 = 0;
    for &b in &payload {
        sum += b as u64;
    }
    data.extend_from_slice(&((sum & 0xFFFF) as u16).to_le_bytes());
    data.extend_from_slice(&0u16.to_le_bytes());
    data.extend_from_slice(&payload);
    let chunks: Vec<&[u8]> = data.chunks(733).collect();

    let mut out = [0u64; 2];
    let start = Instant::now();
    let words = scan_words(&chunks, &mut out).expect("合法输入被拒绝");
    let elapsed = start.elapsed();

    println!("bytes        : {}", payload.len());
    println!("words        : {}", words);
    println!("distance     : {}", out[0]);
    println!("seconds      : {:.6}", elapsed.as_secs_f64());
    println!(
        "bytes/sec    : {:.0}",
        payload.len() as f64 / elapsed.as_secs_f64().max(1e-9)
    );
}
