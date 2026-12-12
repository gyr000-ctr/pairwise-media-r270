//! 性质测试：切块不变性、逐字节慢解一致、非法输入拒绝、常驻预算、八线程、吞吐下限。
use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::time::Instant;

use q25_word_hamming_stream::scan_words;

struct Counting;

thread_local! {
    static ARMED: Cell<bool> = const { Cell::new(false) };
    static LIVE: Cell<usize> = const { Cell::new(0) };
    static PEAK: Cell<usize> = const { Cell::new(0) };
}

fn note(delta: isize) {
    if !ARMED.try_with(|a| a.get()).unwrap_or(false) {
        return;
    }
    let _ = LIVE.try_with(|live| {
        let now = if delta >= 0 {
            live.get().saturating_add(delta as usize)
        } else {
            live.get().saturating_sub((-delta) as usize)
        };
        live.set(now);
        let _ = PEAK.try_with(|peak| {
            if now > peak.get() {
                peak.set(now);
            }
        });
    });
}

unsafe impl GlobalAlloc for Counting {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        note(layout.size() as isize);
        System.alloc(layout)
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        note(-(layout.size() as isize));
        System.dealloc(ptr, layout)
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        note(new_size as isize - layout.size() as isize);
        System.realloc(ptr, layout, new_size)
    }
}

#[global_allocator]
static ALLOC: Counting = Counting;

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

fn framed(payload: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(payload.len() + 8);
    out.extend_from_slice(&(payload.len() as u32).to_le_bytes());
    let mut sum: u64 = 0;
    for &b in payload {
        sum += b as u64;
    }
    out.extend_from_slice(&((sum & 0xFFFF) as u16).to_le_bytes());
    out.extend_from_slice(&0u16.to_le_bytes());
    out.extend_from_slice(payload);
    out
}

fn naive(payload: &[u8]) -> (u64, u64) {
    let mut dist = 0u64;
    for i in 0..payload.len().saturating_sub(1) {
        dist += (payload[i] ^ payload[i + 1]).count_ones() as u64;
    }
    (dist, (payload.len() / 8) as u64)
}

fn split_at(data: &[u8], seed: u64, limit: usize) -> Vec<&[u8]> {
    let mut chunks = Vec::new();
    let mut state = seed | 1;
    let mut i = 0usize;
    while i < data.len() {
        state = state
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        let step = ((state >> 33) as usize % limit) + 1;
        let end = (i + step).min(data.len());
        chunks.push(&data[i..end]);
        i = end;
    }
    if chunks.is_empty() {
        chunks.push(&data[0..0]);
    }
    chunks
}

fn run(chunks: &[&[u8]]) -> (u64, u64) {
    let mut out = [u64::MAX; 2];
    let words = scan_words(chunks, &mut out).expect("合法输入被拒绝");
    assert_eq!(words, out[1], "返回字数与输出字数不一致");
    (out[0], out[1])
}

#[test]
fn chunk_boundaries_do_not_change_counts() {
    for &(seed, n) in &[(11u64, 64usize), (29, 777), (77, 3000)] {
        let payload = payload_of(seed, n);
        let data = framed(&payload);
        let want = naive(&payload);
        for limit in [1usize, 2, 3, 7, 8, 9, 15, 64, 733, data.len().max(1)] {
            let chunks = split_at(&data, seed ^ (limit as u64), limit);
            let got = run(&chunks);
            assert_eq!(got, want, "seed={} limit={} 结果不一致", seed, limit);
        }
        let whole: [&[u8]; 1] = [&data[..]];
        assert_eq!(run(&whole), want, "整块输入与逐字节慢解不一致");
    }
}

#[test]
fn overwrites_and_rejects_malformed() {
    let payload = payload_of(5, 96);
    let data = framed(&payload);
    let want = naive(&payload);

    let mut out = [7u64; 2];
    let words = scan_words(&[&data], &mut out).expect("合法输入被拒绝");
    assert_eq!(words, 96);
    assert_eq!((out[0], out[1]), want, "整块结果与慢解不一致");

    // 覆盖而不是累加
    let again = scan_words(&[&data], &mut out).expect("合法输入被拒绝");
    assert_eq!(again, 96);
    assert_eq!((out[0], out[1]), want, "连续两次调用发生了累加");

    // 每种畸形都拒绝，且拒绝时不改动输出
    let mut broken: Vec<Vec<u8>> = Vec::new();
    let mut short = data.clone();
    short.truncate(data.len() - 3);
    broken.push(short);
    let mut declared = data.clone();
    declared[0] = declared[0].wrapping_add(8);
    broken.push(declared);
    let mut tiny = data.clone();
    tiny[0..4].copy_from_slice(&0u32.to_le_bytes());
    broken.push(tiny);
    let mut reserved = data.clone();
    reserved[6] = 1;
    broken.push(reserved);
    let mut forged = data.clone();
    forged[4] = forged[4] ^ 0x5A;
    broken.push(forged);
    for bad in &broken {
        let mut probe = [9u64; 2];
        assert!(scan_words(&[bad.as_slice()], &mut probe).is_err(), "畸形输入未被拒绝");
        assert_eq!(probe, [9u64; 2], "被拒绝的调用改动了输出");
        let mut split = [4u64; 2];
        assert!(
            scan_words(&split_at(bad, 3, 5), &mut split).is_err(),
            "切块后的畸形输入未被拒绝"
        );
        assert_eq!(split, [4u64; 2], "被拒绝的调用改动了输出");
    }
    let mut narrow = [0u64; 1];
    assert!(scan_words(&[&data], &mut narrow).is_err(), "输出容量不足未被拒绝");

    // 空输入
    let mut zero = [5u64; 2];
    assert_eq!(scan_words(&[&data[0..0]], &mut zero).expect("空输入被拒绝"), 0);
    assert_eq!(zero, [0u64; 2], "空输入没有写 0");

    // 拒绝之后入口仍可用
    let mut back = [0u64; 2];
    assert_eq!(scan_words(&[&data], &mut back).expect("拒绝之后入口不可用"), 96);
    assert_eq!((back[0], back[1]), want, "拒绝之后的结果不一致");
}

#[test]
fn scratch_stays_within_budget() {
    let sizes = [8192usize, 131_072, 1_048_576];
    let mut peaks: Vec<(usize, usize)> = Vec::new();
    for &n in &sizes {
        let payload = payload_of(9, n / 8);
        let data = framed(&payload);
        let head = &data[..11];
        let mid = &data[11..n / 2];
        let tail = &data[n / 2..];
        let mut out = [0u64; 2];
        LIVE.with(|l| l.set(0));
        PEAK.with(|p| p.set(0));
        ARMED.with(|a| a.set(true));
        let result = scan_words(&[head, mid, tail], &mut out);
        ARMED.with(|a| a.set(false));
        let peak = PEAK.with(|p| p.get());
        assert!(result.is_ok(), "合法输入被拒绝");
        assert_eq!(out[1] as usize, n / 8, "字数与输入不符");
        peaks.push((n, peak));
    }
    for &(n, peak) in &peaks {
        assert!(peak <= 8192, "n={} 时常驻 {} B 超过 8 KB 上限", n, peak);
    }
    let small = peaks[0].1;
    let big = peaks[2].1;
    assert!(big <= small.max(1024), "常驻随字节数增长：{} B -> {} B", small, big);
}

#[test]
fn throughput_meets_floor() {
    let n = 8_000_000usize;
    let payload = payload_of(0x5EED, n / 8);
    let data = framed(&payload);
    let chunks = split_at(&data, 0xABCD, 733);
    let mut out = [0u64; 2];
    let mut best = f64::MAX;
    let mut words = 0u64;
    for _ in 0..3 {
        let start = Instant::now();
        words = scan_words(&chunks, &mut out).expect("合法输入被拒绝");
        let secs = start.elapsed().as_secs_f64();
        if secs < best {
            best = secs;
        }
    }
    let rate = payload.len() as f64 / best.max(1e-9);
    assert_eq!(words as usize, n / 8);
    assert!(rate >= 1.0e9, "吞吐仅 {:.3e} 字节/秒", rate);
}

#[test]
fn eight_threads_agree() {
    let payloads: Vec<Vec<u8>> = (0..8).map(|k| payload_of(0x700 + k, 2048)).collect();
    let datas: Vec<Vec<u8>> = payloads.iter().map(|p| framed(p)).collect();
    let want: Vec<(u64, u64)> = datas.iter().map(|d| run(&split_at(d, 17, 733))).collect();
    let results: Vec<(u64, u64)> = std::thread::scope(|scope| {
        let mut handles = Vec::new();
        for data in datas.iter() {
            handles.push(scope.spawn(move || run(&split_at(data, 17, 733))));
        }
        handles
            .into_iter()
            .map(|h| h.join().expect("并发调用失败"))
            .collect::<Vec<_>>()
    });
    assert_eq!(results, want, "八线程并发结果与单线程不一致");
}
