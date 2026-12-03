import React, { useEffect, useState } from "react";
import { 取, 发 } from "../api.js";

export default function 桥纽核() {
  const [核, set核] = useState(null);
  const [概, set概] = useState(null);
  const [错, set错] = useState("");

  const 刷新 = async () => {
    set错("");
    try {
      const [n, g] = await Promise.all([取("/桥纽核"), 取("/总览")]);
      set核(n);
      set概(g);
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => { 刷新(); }, []);

  // 核证同票：桥纽核活对数与总览活对必须一模一样。
  const 同源 = 核 && 概 ? 核.活对数 === 概.活对 : true;

  return (
    <div className="卡">
      <h2>桥纽核</h2>
      <p>域 / 对端 / 桥 / 挂缆同票核对。对端核逐行点名甲端有无、乙端有无、错码对端半截。</p>
      <div className="钮行">
        <button className="主" onClick={刷新}>再核</button>
        <button onClick={async () => { try { await 发("/半截清残"); await 刷新(); } catch (e) { set错(String(e.message || e)); } }}>
          半截清残
        </button>
      </div>
      {错 && <p className="错">{错}</p>}
      {核 && (
        <>
          <p className={核.核对位 === "通过" ? "过" : "漂"}>核对位：{核.核对位}</p>
          <p className={同源 ? "过" : "漂"}>
            活对同票：核证 {核.活对数} / 总览 {概 ? 概.活对 : "-"}
          </p>
          {核.问题?.length > 0 && (
            <ul>{核.问题.map((x, i) => <li key={i} className="漂">{x}</li>)}</ul>
          )}

          <h3>对端核</h3>
          <div className="表壳">
            <table>
              <thead>
                <tr>
                  <th>对号</th><th>甲端</th><th>甲端有无</th>
                  <th>乙端</th><th>乙端有无</th>
                  <th>活</th><th>错码</th><th>点名</th>
                </tr>
              </thead>
              <tbody>
                {(核.对端核 || []).map((r) => (
                  <tr key={r.对号}>
                    <td>{r.对号}</td>
                    <td>{r.甲端 || "空"}</td>
                    <td>{r.甲端有无}</td>
                    <td>{r.乙端 || "空"}</td>
                    <td>{r.乙端有无}</td>
                    <td className={r.活 ? "过" : "漂"}>{r.活}</td>
                    <td className={r.错码 ? "漂" : ""}>{r.错码 || "-"}</td>
                    <td className="漂">{r.点名 || ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(核.对端核 || []).length === 0 && <p className="空">暂无对端核行</p>}
          </div>

          <div className="格" style={{ marginTop: 12 }}>
            {Object.entries(核.总览 || {}).map(([k, v]) => (
              <div className="项" key={k}><span>{k}</span><b>{v}</b></div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
