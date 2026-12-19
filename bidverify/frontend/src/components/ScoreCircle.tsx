import React from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer } from 'recharts'

export const ScoreCircle: React.FC<{ score: number; risk: string }> = ({ score, risk }) => {
  const safe = Math.max(0, Math.min(100, Number(score) || 0))
  const color = risk === 'LOW' ? '#0d9488' : risk === 'HIGH' ? '#dc2626' : '#0284c7'
  const data = [
    { name: 'Score', value: safe },
    { name: 'Remaining', value: 100 - safe },
  ]
  return (
    <div className="relative w-32 h-32 shrink-0">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            innerRadius={42}
            outerRadius={56}
            startAngle={90}
            endAngle={-270}
            dataKey="value"
            stroke="none"
          >
            <Cell fill={color} />
            <Cell fill="#e2e8f0" />
          </Pie>
        </PieChart>
      </ResponsiveContainer>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-2xl font-extrabold" style={{ color }}>{safe.toFixed(0)}%</span>
        <span className="text-[10px] font-semibold text-slate-500 uppercase tracking-wide">{risk}</span>
      </div>
    </div>
  )
}
