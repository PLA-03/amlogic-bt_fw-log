#!/usr/bin/python
# -*- coding: UTF-8 -*-

import sys
import xlrd

# excel解析后的文件作为一个py模块保存
fd_xls=open('xls_dict.py','w')
print ("start parse excel to dict")

#将当前系统输出储存到临时变量  
savedStdout = sys.stdout

#输出重定向到文件  
sys.stdout=fd_xls  


# 读取的文件路径
file_path = r'./BT_FW_log_system.xlsx'

# 获取数据
data = xlrd.open_workbook(file_path)

# 遍历xlsx文件，输出每个sheet的名字
sheet_names = data.sheet_names()

for name in sheet_names : 
    #print  ("sheet_name:", name)

    # 依据sheet name 动态生成变量名
    locals()['list_'+ name] = []
    locals()['dict_'+ name] = {}
    #print  ("list:", 'list'+ name)
    #print  ("dict:", 'dict'+ name)

 
    # 获取sheet
    table = data.sheet_by_name(name)

    # 将sheet内容填充到N维列表
    for i in range(0,table.nrows):
            (locals()['list_'+ name]).append(table.row_values(i))
    #print ("data_list:", (locals()['list_'+ name]))

    # 根据上述列表生成字典(opcode为key, body为value)
    for item in (locals()['list_'+ name]):
        #print ("item:",item)
        # dict["key"] = value
        (locals()['dict_'+ name])[item[0]] = item[1]
        
    print( ('dict_'+ name), "=", (locals()['dict_'+ name]) )
    print ("\n")



#还原系统输出  
sys.stdout = savedStdout

    
fd_xls.close()  
print ("parse excel to dict finished...")
