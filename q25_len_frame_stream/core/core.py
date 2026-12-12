# -*- coding: utf-8 -*-
"""长度前缀媒体帧流解析组件（桩）。

流布局：帧与帧首尾相接，中间没有间隔字节。每帧由 8 字节定长头、载荷与 4 字节
字对齐填充组成：

  头 [0:2]  total_len   小端 uint16，整帧字节数（含头、载荷与填充）
  头 [2:4]  payload_len 小端 uint16，载荷字节数
  头 [4]    flags       小端 uint8，bit0 置位表示载荷末尾带 4 字节时间戳块，
                        其余位必须为 0
  头 [5]    align_words 小端 uint8，填充字数（每字 4 字节，填充字节内容不参与校验）
  头 [6:8]  check       小端 uint16，载荷各字节之和按 65536 取模

载荷布局：

  [0:2]  elem_bytes 小端 uint16，每个样本的字节宽度，只取一、二、四
  [2:4]  count      小端 uint16，样本个数
  随后 count * elem_bytes 字节样本，按出现顺序连续存放
  若 flags 的 bit0 置位，样本之后再跟 4 字节时间戳块

整帧必须自洽：total_len 等于 8 + payload_len + 4 * align_words；payload_len 等于
4 + count * elem_bytes，flags 的 bit0 置位时再加 4；check 与载荷字节和一致。第 k 帧的
样本写在 out_buf[out_off[k] : out_off[k] + out_len[k]]，out_elem[k] 记录该帧的样本
宽度。

调用方把同一段流按任意字节数切成若干块依次交出，块边界可落在任意字节处。
帧容量或样本缓冲容量不足、帧字段自相矛盾、校验不符、或流在帧中途结束，都视为
非法输入并拒绝，且拒绝后组件仍可继续使用。
"""


def scan_frames(chunks, out_off, out_len, out_elem, out_buf):
    """把长度前缀帧流拆成帧，样本写进调用方预分配的缓冲区。

    chunks    -- 字节块序列，块边界可落在任意字节处
    out_off   -- 预分配的帧样本起始偏移数组，长度即帧容量
    out_len   -- 预分配的帧样本长度数组，长度即帧容量
    out_elem  -- 预分配的帧样本宽度数组，长度即帧容量
    out_buf   -- 预分配的样本缓冲区
    返回写出的帧数；输入非法时拒绝。
    """
    raise NotImplementedError
