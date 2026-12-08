"""BBS 项目初始化模块。"""

# 使用 PyMySQL 作为 MySQL 驱动（纯 Python，跨平台安装更稳定）。
# mysqlclient 同样兼容，若已安装 mysqlclient 可注释掉下面两行。
try:
    import pymysql

    pymysql.install_as_MySQLdb()
except ImportError:
    pass
