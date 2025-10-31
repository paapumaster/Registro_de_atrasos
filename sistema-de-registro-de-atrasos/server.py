import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime
import logging
import traceback




# 导入MySQL连接类
from mysqlconnection import db, init_database, get_db_connection

app = Flask(__name__)
app.secret_key = 'clave-secreta-para-desarrollo'

# RUT验证函数（放松验证）
def validar_rut_chileno(rut):
    try:
        # 基本格式验证（放松验证）
        rut = rut.upper().replace(".", "").replace("-", "")
        
        # 检查长度
        if len(rut) < 2:
            print(f"❌ RUT demasiado corto: {rut}")
            return False
            
        # 检查前部分是否为数字
        cuerpo = rut[:-1]
        dv = rut[-1]
        
        if not cuerpo.isdigit():
            print(f"❌ Cuerpo del RUT no es numérico: {cuerpo}")
            return False
            
        # 检查验证位是否为数字或K
        if dv not in '0123456789K':
            print(f"❌ Dígito verificador inválido: {dv}")
            return False
        
        print(f"✅ RUT válido (validación básica): {rut}")
        return True
        
    except Exception as e:
        print(f"❌ Error en validación RUT: {e}")
        return False

def generar_numero_ticket():
    ahora = datetime.now()
    return f"AT-{ahora.strftime('%Y%m%d%H%M%S')}"

def obtener_o_crear_estudiante(rut, curso):
    """获取或创建学生记录"""
    try:
        # 首先尝试查找学生
        estudiante = db.execute_query(
            "SELECT id, nombre FROM estudiantes WHERE rut = %s", 
            (rut,), 
            fetch=True
        )
        
        if not estudiante:
            # 创建新学生记录
            estudiante_id = db.execute_insert(
                "INSERT INTO estudiantes (rut, curso) VALUES (%s, %s)",
                (rut, curso)
            )
            nombre = None
            print(f"✅ Nuevo estudiante creado: {rut}, ID: {estudiante_id}")
        else:
            estudiante_id = estudiante[0]['id']
            nombre = estudiante[0]['nombre']
            # 更新课程信息
            db.execute_query(
                "UPDATE estudiantes SET curso = %s WHERE id = %s",
                (curso, estudiante_id)
            )
            print(f"✅ Estudiante existente: {rut}, ID: {estudiante_id}, Nombre: {nombre}")
        
        return estudiante_id, nombre
        
    except Exception as e:
        print(f"❌ Error en obtener_o_crear_estudiante: {e}")
        return None, None

def contar_atrasos_estudiante(estudiante_id):
    """统计学生的迟到次数"""
    try:
        result = db.execute_query(
            "SELECT COUNT(*) as count FROM atrasos WHERE estudiante = %s",
            (estudiante_id,),
            fetch=True
        )
        
        count = result[0]['count'] if result else 0
        print(f"📊 Atrasos del estudiante {estudiante_id}: {count}")
        return count
        
    except Exception as e:
        print(f"❌ Error en contar_atrasos_estudiante: {e}")
        return 0

# 路由
@app.route("/")
def index():
    return render_template("inicio.jinja")

@app.route("/admin")
def admin():
    try:
        # 获取所有迟到记录
        atrasos = db.execute_query("""
            SELECT a.*, e.rut, e.nombre, e.curso 
            FROM atrasos a 
            JOIN estudiantes e ON a.estudiante = e.id 
            ORDER BY a.hora_llegada DESC
        """, fetch=True) or []
        
        # 获取今日统计
        estadisticas = db.execute_query("""
            SELECT 
                COUNT(*) as total_atrasos,
                COUNT(DISTINCT estudiante) as estudiantes_unicos
            FROM atrasos 
            WHERE DATE(hora_llegada) = CURDATE()
        """, fetch=True)
        
        if estadisticas:
            estadisticas = estadisticas[0]
        else:
            estadisticas = {'total_atrasos': 0, 'estudiantes_unicos': 0}
        
        print(f"📊 Panel admin: {len(atrasos)} atrasos, {estadisticas}")
        return render_template("admin.jinja", atrasos=atrasos, estadisticas=estadisticas, now=datetime.now())
        
    except Exception as e:
        print(f"❌ Error en panel admin: {e}")
        flash(f'Error al cargar el panel de administración: {str(e)}', 'error')
        return render_template("admin.jinja", atrasos=[], estadisticas={'total_atrasos': 0, 'estudiantes_unicos': 0}, now=datetime.now())

@app.route('/crear_ticket', methods=['POST'])
def crear_ticket():
    try:
        rut = request.form['rut'].strip().upper()
        curso = request.form['curso']
        print("=" * 50)
        print("🎫 INICIANDO CREACIÓN DE TICKET")
        print(f"🔍 RUT recibido: '{rut}'")
        print(f"🔍 Curso recibido: '{curso}'")
        
        # 验证RUT
        es_valido = validar_rut_chileno(rut)
        if not es_valido:
            error_msg = f'RUT inválido: {rut}. Formato esperado: 12345678-9'
            print(f"❌ {error_msg}")
            return jsonify({'success': False, 'error': error_msg})
        
        if not curso:
            error_msg = 'Por favor seleccione un curso.'
            print(f"❌ {error_msg}")
            return jsonify({'success': False, 'error': error_msg})
        
        # 获取或创建学生
        estudiante_id, nombre_estudiante = obtener_o_crear_estudiante(rut, curso)
        
        if not estudiante_id:
            error_msg = 'Error al crear/obtener estudiante.'
            print(f"❌ {error_msg}")
            return jsonify({'success': False, 'error': error_msg})
        
        # 统计迟到次数
        total_atrasos = contar_atrasos_estudiante(estudiante_id)
        
        # 生成票号
        numero_ticket = generar_numero_ticket()
        
        # 获取当前时间
        hora_actual = datetime.now()
        
        print(f"📝 Insertando en base de datos:")
        print(f"   - Estudiante ID: {estudiante_id}")
        print(f"   - Número ticket: {numero_ticket}")
        
        # 简化插入：只插入必要的字段
        try:
            result = db.execute_insert(
                "INSERT INTO atrasos (estudiante, numero_ticket) VALUES (%s, %s)",
                (estudiante_id, numero_ticket)
            )
            
            if result:
                print(f"✅ Inserción exitosa. ID: {result}")
                
                # 准备返回数据
                ticket_data = {
                    'success': True,
                    'ticket': {
                        'rut': rut,
                        'curso': curso,
                        'nombre': nombre_estudiante or 'No registrado',
                        'hora': hora_actual.strftime('%H:%M'),
                        'fecha': hora_actual.strftime('%A, %d de %B de %Y'),
                        'numero': numero_ticket,
                        'total_atrasos': total_atrasos + 1
                    }
                }
                
                print("✅ TICKET CREADO EXITOSAMENTE")
                print(f"   - RUT: {rut}")
                print(f"   - Curso: {curso}") 
                print(f"   - Nombre: {nombre_estudiante or 'No registrado'}")
                print(f"   - Número: {numero_ticket}")
                print(f"   - Total atrasos: {total_atrasos + 1}")
                print("=" * 50)
                return jsonify(ticket_data)
            else:
                print("❌ Inserción fallida: execute_insert retornó None")
                return jsonify({'success': False, 'error': 'Error al guardar el registro de atraso'})
                
        except Exception as insert_error:
            print(f"❌ Error durante la inserción: {insert_error}")
            return jsonify({'success': False, 'error': f'Error de base de datos: {str(insert_error)}'})
        
    except Exception as e:
        logging.error(f"❌ Error al crear ticket: {str(e)}")
        print(f"❌ EXCEPCIÓN: {str(e)}")
        print(f"❌ TRAZA COMPLETA: {traceback.format_exc()}")
        return jsonify({'success': False, 'error': 'Error interno del servidor'}), 500

@app.route('/api/estadisticas')
def api_estadisticas():
    """API端点获取统计信息"""
    try:
        # 今日统计
        hoy = db.execute_query("""
            SELECT 
                COUNT(*) as atrasos_hoy,
                COUNT(DISTINCT estudiante) as estudiantes_hoy
            FROM atrasos 
            WHERE DATE(hora_llegada) = CURDATE()
        """, fetch=True)
        
        # 总统计
        total = db.execute_query("""
            SELECT 
                COUNT(*) as total_atrasos,
                COUNT(DISTINCT estudiante) as total_estudiantes
            FROM atrasos
        """, fetch=True)
        
        return jsonify({
            'hoy': hoy[0] if hoy else {'atrasos_hoy': 0, 'estudiantes_hoy': 0},
            'total': total[0] if total else {'total_atrasos': 0, 'total_estudiantes': 0}
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/test_rut/<rut>')
def test_rut(rut):
    """测试RUT验证的端点"""
    es_valido = validar_rut_chileno(rut)
    return jsonify({
        'rut': rut,
        'es_valido': es_valido,
        'mensaje': 'RUT válido' if es_valido else 'RUT inválido'
    })

@app.route('/debug/db')
def debug_db():
    """调试数据库状态"""
    try:
        # 测试连接
        test_result = db.execute_query("SELECT 1 as test", fetch=True)
        
        # 获取表信息
        tables = db.execute_query("SHOW TABLES", fetch=True)
        
        # 获取表结构
        atrasos_structure = db.execute_query("DESCRIBE atrasos", fetch=True) if tables else []
        estudiantes_structure = db.execute_query("DESCRIBE estudiantes", fetch=True) if tables else []
        
        # 获取数据计数
        estudiantes_count = db.execute_query("SELECT COUNT(*) as count FROM estudiantes", fetch=True)
        atrasos_count = db.execute_query("SELECT COUNT(*) as count FROM atrasos", fetch=True)
        
        # 获取最新记录
        latest_atrasos = db.execute_query("""
            SELECT a.*, e.rut, e.nombre 
            FROM atrasos a 
            JOIN estudiantes e ON a.estudiante = e.id 
            ORDER BY a.hora_llegada DESC 
            LIMIT 5
        """, fetch=True) or []
        
        return jsonify({
            'database_status': 'connected' if test_result else 'disconnected',
            'tables': [list(t.values())[0] for t in tables] if tables else [],
            'atrasos_structure': atrasos_structure,
            'estudiantes_structure': estudiantes_structure,
            'counts': {
                'estudiantes': estudiantes_count[0]['count'] if estudiantes_count else 0,
                'atrasos': atrasos_count[0]['count'] if atrasos_count else 0
            },
            'latest_atrasos': [
                {
                    'id': a['id'],
                    'rut': a['rut'],
                    'nombre': a['nombre'],
                    'numero_ticket': a.get('numero_ticket', 'N/A'),
                    'hora_llegada': str(a['hora_llegada']) if a.get('hora_llegada') else 'N/A'
                }
                for a in latest_atrasos
            ]
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/fix_database')
def fix_database():
    """修复数据库端点"""
    try:
        print("🔧 Ejecutando reparación de base de datos...")
        
        # 检查并添加缺失的列
        structure = db.execute_query("DESCRIBE atrasos", fetch=True)
        if structure:
            column_names = [col['Field'] for col in structure]
            
            # 添加 numero_ticket 如果不存在
            if 'numero_ticket' not in column_names:
                db.execute_query("""
                    ALTER TABLE atrasos 
                    ADD COLUMN numero_ticket VARCHAR(50) UNIQUE
                """)
                print("✅ Columna 'numero_ticket' añadida")
            
            # 确保 hora_llegada 有默认值
            hora_col = next((col for col in structure if col['Field'] == 'hora_llegada'), None)
            if hora_col and hora_col.get('Default') != 'CURRENT_TIMESTAMP':
                db.execute_query("""
                    ALTER TABLE atrasos 
                    MODIFY COLUMN hora_llegada DATETIME DEFAULT CURRENT_TIMESTAMP
                """)
                print("✅ Columna 'hora_llegada' reparada")
        
        return jsonify({'success': True, 'message': 'Base de datos reparada exitosamente'})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.teardown_appcontext
def close_db_connection(exception):
    """在应用上下文结束时关闭数据库连接"""
    db.disconnect()

if __name__ == "__main__":
    print("🚀 Iniciando Sistema de Registro de Atrasos...")
    print("📦 Inicializando base de datos MySQL...")
    
    if init_database():
        print("✅ Sistema listo!")
        print("🌐 Accede a: http://localhost:5000")
        print("🧪 Para probar RUTs: http://localhost:5000/test_rut/12345678-9")
        print("🔧 Para debug DB: http://localhost:5000/debug/db")
        print("🛠️ Para reparar DB: http://localhost:5000/fix_database")
        app.run(debug=True, host='0.0.0.0', port=5000)
    else:
        print("❌ No se pudo inicializar el sistema. Verifica la configuración de MySQL.")