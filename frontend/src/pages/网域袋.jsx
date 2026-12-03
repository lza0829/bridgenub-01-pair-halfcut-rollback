import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 网域袋() {
  const [rows, setRows] = useState([]);
  const [附着, set附着] = useState([]);
  const [错, set错] = useState("");

  const 刷新 = async () => {
    set错("");
    try {
      const [r, a] = await Promise.all([取("/网域袋"), 取("/对端附着")]);
      setRows(r);
      set附着(a);
    } catch (e) {
      set错(String(e.message || e));
    }
  };
  useEffect(() => { 刷新(); }, []);

  return (
    <div className="卡">
      <h2>网域袋</h2>
      <p>
        网络命名空间入册；冻域不可建桥成对。附着票只作对端口侧的票证，
        不另立第二套活对口径。
      </p>
      <div className="钮行"><button onClick={刷新}>刷新</button></div>
      {错 && <p className="错">{错}</p>}
      <Table rows={rows} />

      <h3 style={{ marginTop: 16 }}>域附着票证</h3>
      <div className="表壳">
        <table>
          <thead><tr><th>域号</th><th>端数</th><th>票数</th></tr></thead>
          <tbody>
            {附着.map((a) => (
              <tr key={a.域号}><td>{a.域号}</td><td>{a.端数}</td><td>{a.票数}</td></tr>
            ))}
          </tbody>
        </table>
        {附着.length === 0 && <p className="空">暂无附着</p>}
      </div>
    </div>
  );
}
