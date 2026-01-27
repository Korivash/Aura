module.exports = {
  apps: [{
    name: 'aura-bot',
    script: 'start.py',
    interpreter: 'python',
    cwd: './',
    
    // Auto-restart on crash
    autorestart: true,
    watch: false,
    max_memory_restart: '1G',
    
    // Restart if not responsive
    min_uptime: '10s',
    max_restarts: 50,
    restart_delay: 5000,
    
    // Exponential backoff restart
    exp_backoff_restart_delay: 100,
    
    // Kill timeout
    kill_timeout: 10000,
    
    // Logs
    error_file: './logs/pm2-error.log',
    out_file: './logs/pm2-out.log',
    log_file: './logs/pm2-combined.log',
    time: true,
    
    // Environment
    env: {
      NODE_ENV: 'production',
      PYTHONUNBUFFERED: '1'
    },
    
    // Cron restart (optional - restart daily at 4am)
    // cron_restart: '0 4 * * *',
  }]
};
