import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";

const 坏法 = [
  ["甲落乙回", "甲亮乙空"],
  ["乙落甲回", "乙亮甲空"],
];

export default function 联通屏() {
  const [概, set概] = useState(null);
  const [对, set对] = useState([]);
  const [核, set核] = useState(null);
  const [空桩, set空桩] = useState([]);
  const [错, set错] = useState("");

  const 刷新 = async () => {
    set错("");
    try {
      const [g, d, n, k] = await Promise.all([
        取("/总览"),
        取("/对端口"),
        取("/桥纽核"),
        取("/空桩"),
      ]);
      set概(g);
      set对(d);
      set核(n);
      set空桩(k);
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => { 刷新(); }, []);

  const 跑 = async (fn) => {
    set错("");
    try {
      await fn();
      await 刷新();
    } catch (e) {
      set错(String(e.message || e));
    }
  };

  // 徽与计数直取对端口侧字段，前端不本地加减；核证活对数与总览活对同源。
  const 活数 = 概 ? 概.活对 : 0;
  const 残数 = 概 ? 概["半截对"] : 0;
  const 同源 = 概 && 核 ? 概.活对 === 核.活对数 : true;

  return (
    <div className="卡">
      <h2>联通屏</h2>
      <p>
        清台后成对、建桥、挂缆，再占忙强拆看拆缆账。半截窗口内，甲端亮乙端空 / 乙端亮甲端空
        一律画「残端」，不画活对；活对徽与桥纽核同一计数源。
      </p>
      <div className="钮行">
        <button className="主" onClick={() => 跑(() => 发("/演示清台"))}>演示清台</button>
        <button className="次主" onClick={() => 跑(() => 发("/演示成对"))}>演示成对</button>
        {坏法.map(([故障, 标签]) => (
          <button key={`中途-${故障}`}
            onClick={() => 跑(() => 发("/对端成对", { 故障, 密钥: `成对|${故障}|联通` }))}>
            中途 {标签}
          </button>
        ))}
        {坏法.map(([故障, 标签]) => (
          <button key={`残端-${故障}`}
            onClick={() => 跑(() => 发("/造半截残端", { 故障, 密钥: `半截|${故障}|联通` }))}>
            造残 {标签}
          </button>
        ))}
        <button onClick={() => 跑(() => 发("/半截清残"))}>半截清残</button>
        <button onClick={() => 刷新()}>刷新</button>
      </div>
      {错 && <p className="错">{错}</p>}

      {概 && (
        <div className="格">
          <div className="项"><span>活对</span><b>{活数}</b></div>
          <div className="项"><span>半截对</span><b className={残数 ? "漂" : ""}>{残数}</b></div>
          <div className="项"><span>对数</span><b>{概.对数}</b></div>
          <div className="项"><span>桥数</span><b>{概.桥数}</b></div>
          <div className="项"><span>挂缆数</span><b>{概.挂缆数}</b></div>
          <div className="项"><span>拆账行</span><b>{概.拆账行}</b></div>
        </div>
      )}

      {核 && !同源 && (
        <p className="漂">活对计数源分歧：总览 {概.活对} / 核证 {核.活对数}</p>
      )}

      <h3>对端徽（甲端 / 乙端分列）</h3>
      <div className="表壳">
        <table>
          <thead>
            <tr><th>对号</th><th>活对徽</th><th>甲端</th><th>乙端</th><th>错码</th></tr>
          </thead>
          <tbody>
            {对.map((r) => (
              <tr key={r.对号}>
                <td>{r.对号}</td>
                <td className={r.活 === 1 ? "过" : "漂"}>{r.活对徽}</td>
                <td>{r.甲端 || "空"}</td>
                <td>{r.乙端 || "空"}</td>
                <td>{r.错码 || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {对.length === 0 && <p className="空">暂无行</p>}
      </div>

      <h2 style={{ marginTop: 18 }}>空桩</h2>
      <div className="表壳">
        <table>
          <thead><tr><th>名</th><th>说明</th><th>态</th></tr></thead>
          <tbody>
            {(空桩 || []).map((r) => (
              <tr key={r.名}><td>{r.名}</td><td>{r.说明}</td><td>{r.态}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
