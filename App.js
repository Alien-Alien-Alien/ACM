import React, { useState, useEffect } from 'react';
import OrbitalVisualizer from './components/OrbitalVisualizer';

const OrbitalDashboard = () => {
  const [simData, setSimData] = useState(null);
  const [status, setStatus] = useState("OFFLINE");

  useEffect(() => {
    const fetchTelemetry = async () => {
      try {
        const response = await fetch('http://localhost:8000/api/visualization/snapshot');
        if (!response.ok) throw new Error("Backend Error");
        const data = await response.json();
        setSimData(data);
        setStatus("LIVE");
      } catch (error) {
        setStatus("ERROR: CONNECTION LOST");
        console.error("Failed to fetch telemetry:", error);
      }
    };

    fetchTelemetry();
    const interval = setInterval(fetchTelemetry, 1000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div style={{ display: 'flex', height: '100vh', width: '100vw', backgroundColor: '#000', overflow: 'hidden' }}>
      
      {/* 3D Simulation View */}
      <div style={{ flex: 3, position: 'relative' }}>
        <OrbitalVisualizer data={simData} />
        <div style={{ position: 'absolute', top: 20, left: 20, pointerEvents: 'none' }}>
          <h1 style={{ color: '#fff', margin: 0, fontSize: '1.5rem', letterSpacing: '2px' }}>AETHER // CORE</h1>
          <span style={{ color: status === "LIVE" ? "#00ff00" : "#ff0000", fontWeight: 'bold' }}>● {status}</span>
        </div>
      </div>

      {/* Side Data Panel */}
      <div style={{ 
        flex: 1, 
        backgroundColor: '#0a0a0a', 
        color: '#00ff00', 
        padding: '1.5rem', 
        fontFamily: 'monospace', 
        borderLeft: '1px solid #333',
        overflowY: 'auto'
      }}>
        <h2 style={{ borderBottom: '2px solid #00ff00', paddingBottom: '10px' }}>ORBITAL INSIGHT v1.0</h2>
        
        <div style={{ background: '#111', padding: '10px', borderRadius: '4px', margin: '1rem 0' }}>
          <p><strong>TIMESTAMP:</strong> {simData?.timestamp || "---"}</p>
          <p><strong>DEBRIS_COUNT:</strong> {simData?.debris_cloud?.length || 0}</p>
        </div>
        
        <div style={{ marginTop: '2rem' }}>
          <h4>GROUND TRACK (MERCATOR)</h4>
          <div style={{ height: '180px', border: '1px solid #222', background: '#050505', position: 'relative' }}>
             {/* Future D3.js implementation goes here */}
             <div style={{ textAlign: 'center', paddingTop: '70px', color: '#333' }}>[ MAP_RENDER_PENDING ]</div>
          </div>
        </div>

        <div style={{ marginTop: '2rem' }}>
          <h4>CONJUNCTION MONITOR</h4>
          <div style={{ border: '1px solid #222', padding: '10px' }}>
            <p style={{ color: '#888' }}>No immediate threats detected.</p>
          </div>
        </div>

        <footer style={{ marginTop: 'auto', paddingTop: '2rem', fontSize: '0.7rem', color: '#444' }}>
          IIIT_TRICHY // HACKATHON_BUILD_2026
        </footer>
      </div>
    </div>
  );
};

export default OrbitalDashboard;