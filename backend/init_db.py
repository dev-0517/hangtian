"""初始化 hangtian 数据库：只建库、建表，不预置任何账号。
账号由用户在登录页自行注册。
用法：python init_db.py（连接参数可用环境变量 HT_DB_* 覆盖）。
"""
import os

import pymysql

CFG = {
    "host": os.getenv("HT_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("HT_DB_PORT", "3306")),
    "user": os.getenv("HT_DB_USER", "root"),
    "password": os.getenv("HT_DB_PASSWORD", "root"),
    "charset": "utf8mb4",
}


def main() -> None:
    conn = pymysql.connect(**CFG)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE DATABASE IF NOT EXISTS hangtian DEFAULT CHARACTER SET utf8mb4")
            cur.execute("USE hangtian")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                  id INT AUTO_INCREMENT PRIMARY KEY,
                  username VARCHAR(64) NOT NULL UNIQUE,
                  phone VARCHAR(20) NULL UNIQUE,
                  email VARCHAR(120) NULL UNIQUE,
                  password_hash CHAR(64) NOT NULL,
                  role VARCHAR(32) NOT NULL DEFAULT '观察员',
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
        conn.commit()
        print("hangtian 数据库初始化完成（未预置账号，请在登录页注册）")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
