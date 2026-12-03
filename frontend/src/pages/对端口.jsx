import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";

// 半截坏法：供演示对端口/网域袋各自动作，不在前端本地加减活对。
const 坏法 = [
  ["甲落乙回", "甲端亮 · 乙端空"],
  ["乙落甲回", "乙端亮 · 甲端空"],
];

export default function 对端口() {
  const [rows, setRows] = useState([]);
  const [错配, set错配] = useState([]);
  const [附着, set附着] = useState([]);
  const [概, set概] = useState(null);
  const [错, set错] = useState("");
  const [忙, set忙] = useState(false);

  const 刷新 = async () => {
    set错("");
    try {
      const [r, e, a, g] = await Promise.all([
        取("/对端口"),
        取("/半截错配"),
        取("/对端附着"),
        取("/总览"),
      ]);
      setRows(r);
      set错配(e);
      set附着(a);
      set概(g);
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => { 刷新(); }, []);

  const 跑 = async (fn) => {
    set忙(true);
    set错("");
    try {
      await fn();
      await 刷新();
    } catch (e) {
      set错(String(e.message || e));
    } finally {
      set忙(false);
    }
  };

  // 计数一律取总览同源字段，前端不在行上本地加减。
  const 活数 = 概 ? 概.活对 : 0;
  const 残数 = 概 ? 概["半截对"] : 0;

  return (
    <div className="卡">
      <h2>对端口</h2>
      <p>
        虚接口两端分挂两网域。甲端 / 乙端分列，各带 有无 旗标；活对徽只看对端口侧一条口径，
        半截残端记「残端」，永不并入活对。
      </p>
      <div className="钮行">
        <button className="主" disabled={忙}
          onClick={() => 跑(() => 发("/演示成对"))}>演示成对</button>
        {坏法.map(([故障, 标签]) => (
          <button key={`中途-${故障}`} disabled={忙}
            onClick={() => 跑(() => 发("/对端成对", { 故障, 密钥: `成对|${故障}|演示` }))}>
            中途 {标签}
          </button>
        ))}
        {坏法.map(([故障, 标签]) => (
          <button key={`残端-${故障}`} disabled={忙}
            onClick={() => 跑(() => 发("/造半截残端", { 故障, 密钥: `半截|${故障}|演示` }))}>
            造残 {标签}
          </button>
        ))}
        <button className="次主" disabled={忙}
          onClick={() => 跑(() => 发("/半截收口"))}>半截收口</button>
        <button disabled={忙}
          onClick={() => 跑(() => 发("/半截清残"))}>半截清残</button>
        <button onClick={刷新}>刷新</button>
      </div>
      {错 && <p className="错">{错}</p>}

      <div className="格">
        <div className="项"><span>活对（同源）</span><b>{活数}</b></div>
        <div className="项"><span>半截残端</span><b>{残数}</b></div>
        <div className="项"><span>对数</span><b>{rows.length}</b></div>
      </div>

      <div className="表壳">
        <table>
          <thead>
            <tr>
              <th>对号</th>
              <th>活对徽</th>
              <th>甲端</th>
              <th>甲端有无</th>
              <th>乙端</th>
              <th>乙端有无</th>
              <th>甲域</th>
              <th>乙域</th>
              <th>错码</th>
              <th>票权</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.对号}>
                <td>{r.对号}</td>
                <td className={r.活 === 1 ? "过" : r.错码 ? "漂" : ""}>{r.活对徽}</td>
                <td>{r.甲端 || "空"}</td>
                <td>{r.甲端有无}</td>
                <td>{r.乙端 || "空"}</td>
                <td>{r.乙端有无}</td>
                <td>{r.甲域}</td>
                <td>{r.乙域}</td>
                <td className={r.错码 ? "漂" : ""}>{r.错码 || "-"}</td>
                <td>{r.票权}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="空">暂无行</p>}
      </div>

      {错配.length > 0 && (
        <>
          <h3>半截错配点名</h3>
          <ul>
            {错配.map((v) => <li key={v.对号} className="漂">{v.点名}</li>)}
          </ul>
        </>
      )}

      <h3 style={{ marginTop: 16 }}>网域袋附着（票证，不另立活对口径）</h3>
      <div className="表壳">
        <table>
          <thead><tr><th>域号</th><th>端数</th><th>票数</th></tr></thead>
          <tbody>
            {附着.map((a) => (
              <tr key={a.域号}><td>{a.域号}</td><td>{a.端数}</td><td>{a.票数}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
