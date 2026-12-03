import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";

export default function 拆缆账() {
  const [rows, setRows] = useState([]);
  const [旁, set旁] = useState([]);
  const [错, set错] = useState("");

  const 刷新 = async () => {
    set错("");
    try {
      const [r, p] = await Promise.all([取("/拆缆账"), 取("/拆缆账旁听")]);
      setRows(r);
      set旁(p);
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => { 刷新(); }, []);

  return (
    <div className="卡">
      <h2>拆缆账</h2>
      <p>
        忙点强拆失败闭在此落行，缆仍保持挂/忙。旁听列把账行对应的口若落在半截对，
        就地单独点名（甲端亮乙端空 / 乙端亮甲端空），邻域票不串进本账。
      </p>
      <div className="钮行"><button onClick={刷新}>刷新</button></div>
      {错 && <p className="错">{错}</p>}

      <h3>拆缆账行</h3>
      <div className="表壳">
        <table>
          <thead><tr><th>账号</th><th>缆号</th><th>仍忙因</th><th>错码</th><th>记时</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.账号}>
                <td>{r.账号}</td><td>{r.缆号}</td><td>{r.仍忙因}</td>
                <td>{r.错码}</td><td>{r.记时}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="空">暂无行</p>}
      </div>

      <h3 style={{ marginTop: 16 }}>半截旁听</h3>
      <div className="表壳">
        <table>
          <thead>
            <tr>
              <th>账号</th><th>口名</th><th>对号</th>
              <th>甲端</th><th>甲端有无</th><th>乙端</th><th>乙端有无</th>
              <th>活</th><th>点名</th>
            </tr>
          </thead>
          <tbody>
            {旁.map((r) => (
              <tr key={r.账号}>
                <td>{r.账号}</td><td>{r.口名}</td><td>{r.对号}</td>
                <td>{r.甲端 || "空"}</td><td>{r.甲端有无}</td>
                <td>{r.乙端 || "空"}</td><td>{r.乙端有无}</td>
                <td className={r.活 ? "过" : "漂"}>{r.活}</td>
                <td className="漂">{r.点名 || ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {旁.length === 0 && <p className="空">暂无旁听行</p>}
      </div>
    </div>
  );
}
