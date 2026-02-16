import os
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.server_api import ServerApi
from datetime import datetime, timedelta

# ========== CONFIGURACIoN INICIAL ==========
load_dotenv()
URI_MONGO = os.getenv('MONGO_URI')
cliente = MongoClient(URI_MONGO, server_api=ServerApi('1'))
base_datos = cliente["sample_analytics"]

# Verificar conexion
try:
    cliente.admin.command('ping')
    print("Conectado a MongoDB Atlas")
except Exception as e:
    print(f"Error de conexion: {e}")
    exit(1)

# Colecciones
clientes = base_datos["customers"]
cuentas = base_datos["accounts"]
transacciones = base_datos["transactions"] 

# ========== FUNCIoN AUXILIAR PARA MOSTRAR SEPARADORES ==========
def mostrar_titulo(ejercicio, descripcion):
    print("\n" + "="*60)
    print(f" {ejercicio} – {descripcion}")
    print("="*60)

# ========== FECHA MaXIMA GLOBAL ==========
print("\n⏳ Calculando fecha mas reciente de transacciones...")
pipeline_fecha_max = [
    {"$unwind": "$transactions"},
    {"$group": {"_id": None, "max_fecha": {"$max": "$transactions.date"}}}
]
resultado_fecha = list(transacciones.aggregate(pipeline_fecha_max))
if resultado_fecha:
    fecha_max_global = resultado_fecha[0]["max_fecha"]
    print(f"  ultima transaccion registrada: {fecha_max_global.strftime('%Y-%m-%d')}")
else:
    fecha_max_global = datetime.now()
    print("  No se encontraron transacciones, se usara fecha actual.")

fecha_limite_6m = fecha_max_global - timedelta(days=180)
fecha_limite_12m = fecha_max_global - timedelta(days=365)

# ========== EJERCICIO 2.1 ==========
mostrar_titulo("2.1", "Transacciones por cliente")

pipeline_21 = [
    {"$unwind": "$transactions"},
    {"$group": {
        "_id": "$account_id",
        "num_trans_cuenta": {"$sum": 1},
        "suma_total_cuenta": {"$sum": {"$toDouble": "$transactions.total"}}
    }},
    {"$lookup": {
        "from": "customers",
        "localField": "_id",
        "foreignField": "accounts",
        "as": "info_cliente"
    }},
    {"$unwind": {"path": "$info_cliente", "preserveNullAndEmptyArrays": True}},
    {"$group": {
        "_id": "$info_cliente._id",
        "nombre_completo": {"$first": "$info_cliente.name"},
        "direccion": {"$first": "$info_cliente.address"},
        "total_transacciones": {"$sum": "$num_trans_cuenta"},
        "total_invertido": {"$sum": "$suma_total_cuenta"}
    }},
    {"$addFields": {
        "promedio_monto": {
            "$cond": {
                "if": {"$gt": ["$total_transacciones", 0]},
                "then": {"$divide": ["$total_invertido", "$total_transacciones"]},
                "else": 0
            }
        },
        "ciudad": {
            "$cond": {
                "if": {"$isArray": {"$split": ["$direccion", ","]}},
                "then": {
                    "$trim": {
                        "input": {
                            "$arrayElemAt": [
                                {"$split": ["$direccion", ","]},
                                {"$max": [
                                    {"$subtract": [
                                        {"$size": {"$split": ["$direccion", ","]}}, 
                                        2
                                    ]}, 
                                    0
                                ]}
                            ]
                        }
                    }
                },
                "else": "DESCONOCIDA"
            }
        }
    }},
    {"$project": {
        "nombre_completo": 1,
        "ciudad": 1,
        "num_transacciones": "$total_transacciones",
        "promedio_monto": {"$round": ["$promedio_monto", 2]}
    }},
    {"$sort": {"num_transacciones": -1}}
]

resultados_21 = list(transacciones.aggregate(pipeline_21))
print(f"👥 Clientes con actividad: {len(resultados_21)}")
print("\n🏆 Top 10:")
for idx, r in enumerate(resultados_21[:10], 1):
    print(f"   {idx}. {r['nombre_completo']} ({r['ciudad']})")
    print(f"       Transacciones: {r['num_transacciones']} - Promedio: ${r['promedio_monto']:,.2f}")

# ========== EJERCICIO 2.2 ==========
mostrar_titulo("2.2", "Clasificacion por balance total")

pipeline_22 = [
    {"$unwind": "$transactions"},
    {"$group": {
        "_id": "$account_id",
        "balance_cuenta": {"$sum": {"$toDouble": "$transactions.total"}}
    }},
    {"$lookup": {
        "from": "customers",
        "localField": "_id",
        "foreignField": "accounts",
        "as": "cliente"
    }},
    {"$unwind": "$cliente"},
    {"$group": {
        "_id": "$cliente._id",
        "nombre": {"$first": "$cliente.name"},
        "balance_total": {"$sum": "$balance_cuenta"}
    }},
    {"$addFields": {
        "categoria": {
            "$switch": {
                "branches": [
                    {"case": {"$lt": ["$balance_total", 5000]}, "then": "Bajo"},
                    {"case": {"$and": [
                        {"$gte": ["$balance_total", 5000]},
                        {"$lte": ["$balance_total", 20000]}
                    ]}, "then": "Medio"},
                    {"case": {"$gt": ["$balance_total", 20000]}, "then": "Alto"}
                ],
                "default": "Sin clasificar"
            }
        }
    }},
    {"$project": {
        "nombre": 1,
        "categoria": 1,
        "balance_total": {"$round": ["$balance_total", 2]}
    }},
    {"$sort": {"balance_total": -1}}
]

resultados_22 = list(transacciones.aggregate(pipeline_22))
print(f"Clientes clasificados: {len(resultados_22)}")
print("\nEjemplos:")
for r in resultados_22[:15]:
    print(f"   {r['categoria']} – {r['nombre']} (${r['balance_total']:,.2f})")

# ========== EJERCICIO 2.3 ==========
mostrar_titulo("2.3", "Cliente con mayor balance por ciudad")

pipeline_23 = [
    {"$unwind": "$transactions"},
    {"$group": {
        "_id": "$account_id",
        "balance_cuenta": {"$sum": {"$toDouble": "$transactions.total"}}
    }},
    {"$lookup": {
        "from": "customers",
        "localField": "_id",
        "foreignField": "accounts",
        "as": "cliente"
    }},
    {"$unwind": "$cliente"},
    {"$group": {
        "_id": "$cliente._id",
        "nombre": {"$first": "$cliente.name"},
        "direccion": {"$first": "$cliente.address"},
        "balance_total": {"$sum": "$balance_cuenta"}
    }},
    {"$addFields": {
        "ciudad": {
            "$cond": {
                "if": {"$isArray": {"$split": ["$direccion", ","]}},
                "then": {
                    "$trim": {
                        "input": {
                            "$arrayElemAt": [
                                {"$split": ["$direccion", ","]},
                                {"$max": [
                                    {"$subtract": [
                                        {"$size": {"$split": ["$direccion", ","]}}, 
                                        2
                                    ]}, 
                                    0
                                ]}
                            ]
                        }
                    }
                },
                "else": "DESCONOCIDA"
            }
        }
    }},
    {"$sort": {"ciudad": 1, "balance_total": -1}},
    {"$group": {
        "_id": "$ciudad",
        "nombre": {"$first": "$nombre"},
        "total": {"$first": "$balance_total"}
    }},
    {"$project": {
        "ciudad": "$_id",
        "nombre": 1,
        "total": {"$round": ["$total", 2]},
        "_id": 0
    }},
    {"$sort": {"total": -1}}
]

resultados_23 = list(transacciones.aggregate(pipeline_23))
print(f"🌆 Ciudades representadas: {len(resultados_23)}")
print("\nLideres por ciudad:")
for r in resultados_23[:15]:
    print(f"  {r['ciudad']} → {r['nombre']} (${r['total']:,.2f})")

# ========== EJERCICIO 2.4 ==========
mostrar_titulo("2.4", f"Top 10 transacciones ultimos 6 meses (desde {fecha_limite_6m.strftime('%Y-%m-%d')})")

pipeline_24 = [
    {"$unwind": "$transactions"},
    {"$match": {"transactions.date": {"$gte": fecha_limite_6m}}},
    {"$addFields": {"monto_num": {"$toDouble": "$transactions.total"}}},
    {"$sort": {"monto_num": -1}},
    {"$limit": 10},
    {"$lookup": {
        "from": "customers",
        "localField": "account_id",
        "foreignField": "accounts",
        "as": "cliente"
    }},
    {"$unwind": "$cliente"},
    {"$project": {
        "monto": {"$round": ["$monto_num", 2]},
        "fecha": "$transactions.date",
        "tipo": "$transactions.transaction_code",
        "simbolo": "$transactions.symbol",
        "cliente_nombre": "$cliente.name",
        "cliente_email": "$cliente.email",
        "cuenta": "$account_id",
        "_id": 0
    }}
]

resultados_24 = list(transacciones.aggregate(pipeline_24))
print(f"Transacciones encontradas: {len(resultados_24)}")
for i, r in enumerate(resultados_24, 1):
    print(f"\n   {i}.  ${r['monto']:,.2f} - {r['fecha'].strftime('%Y-%m-%d')}")
    print(f"      {r['tipo'].upper()} de {r['simbolo']} | Cuenta: {r['cuenta']}")
    print(f"      Cliente: {r['cliente_nombre']} ({r['cliente_email']})")

# ========== EJERCICIO 2.6 ==========
mostrar_titulo("2.6", "Transacciones agrupadas por mes y tipo")

pipeline_26 = [
    {"$unwind": "$transactions"},
    {"$addFields": {
        "mes": {"$dateToString": {"format": "%Y-%m", "date": "$transactions.date"}},
        "tipo": "$transactions.transaction_code",
        "monto_num": {"$toDouble": "$transactions.total"}
    }},
    {"$group": {
        "_id": {"mes": "$mes", "tipo": "$tipo"},
        "total_monto": {"$sum": "$monto_num"},
        "num_trans": {"$sum": 1}
    }},
    {"$addFields": {
        "promedio": {"$divide": ["$total_monto", "$num_trans"]}
    }},
    {"$project": {
        "mes": "$_id.mes",
        "tipo": "$_id.tipo",
        "total_monto": {"$round": ["$total_monto", 2]},
        "num_trans": 1,
        "promedio": {"$round": ["$promedio", 2]},
        "_id": 0
    }},
    {"$sort": {"mes": 1, "tipo": 1}}
]

resultados_26 = list(transacciones.aggregate(pipeline_26))
print(f"Total de grupos mes-tipo: {len(resultados_26)}")
for r in resultados_26:
    print(f"\n   {r['mes']} | Tipo: {r['tipo'].upper()}")
    print(f"      Total: ${r['total_monto']:,.2f} | Promedio: ${r['promedio']:.2f} | Operaciones: {r['num_trans']}")

# ========== EJERCICIO 2.7 ==========
mostrar_titulo("2.7", "Clientes inactivos (sin transacciones)")

cuentas_con_trans = transacciones.aggregate([
    {"$unwind": "$transactions"},
    {"$group": {"_id": "$account_id"}}
])
cuentas_activas = [doc["_id"] for doc in cuentas_con_trans]

pipeline_27 = [
    {"$match": {}},
    {"$addFields": {
        "tiene_trans": {
            "$anyElementTrue": {
                "$map": {
                    "input": "$accounts",
                    "as": "cuenta",
                    "in": {"$in": ["$$cuenta", cuentas_activas]}
                }
            }
        }
    }},
    {"$match": {"tiene_trans": False}},
    {"$project": {
        "username": 1,
        "name": 1,
        "email": 1,
        "address": 1,
        "accounts": 1,
        "_id": 1
    }}
]

inactivos = list(clientes.aggregate(pipeline_27))
base_datos["inactive_customers"].drop()
if inactivos:
    base_datos["inactive_customers"].insert_many(inactivos)
    print(f"{len(inactivos)} clientes inactivos almacenados en 'inactive_customers'")
    print("\nPrimeros 5:")
    for c in inactivos[:5]:
        print(f"   - {c['name']} ({c['email']}) | Cuentas: {c['accounts']}")
else:
    print("ℹNo se encontraron clientes inactivos.")

# ========== EJERCICIO 2.8 ==========
mostrar_titulo("2.8", "Resumen por tipo de cuenta")

pipeline_28 = [
    {"$unwind": "$products"},
    {"$lookup": {
        "from": "transactions",
        "let": {"cuenta_id": "$account_id"},
        "pipeline": [
            {"$unwind": "$transactions"},
            {"$match": {"$expr": {"$eq": ["$account_id", "$$cuenta_id"]}}},
            {"$group": {
                "_id": None,
                "balance": {"$sum": {"$toDouble": "$transactions.total"}}
            }}
        ],
        "as": "balance_info"
    }},
    {"$addFields": {
        "balance": {"$ifNull": [{"$arrayElemAt": ["$balance_info.balance", 0]}, 0]}
    }},
    {"$group": {
        "_id": "$products",
        "total_cuentas": {"$sum": 1},
        "balance_total": {"$sum": "$balance"}
    }},
    {"$addFields": {
        "balance_promedio": {"$divide": ["$balance_total", "$total_cuentas"]}
    }},
    {"$project": {
        "tipo_cuenta": "$_id",
        "total_cuentas": 1,
        "balance_promedio": {"$round": ["$balance_promedio", 2]},
        "balance_total": {"$round": ["$balance_total", 2]},
        "_id": 0
    }}
]

resumen_tipos = list(cuentas.aggregate(pipeline_28))
base_datos["account_summaries"].drop()
if resumen_tipos:
    base_datos["account_summaries"].insert_many(resumen_tipos)
    print("Resumen guardado en 'account_summaries'")
    for r in resumen_tipos:
        print(f"\n   Tipo: {r['tipo_cuenta']}")
        print(f"      Cuentas: {r['total_cuentas']} | Balance total: ${r['balance_total']:,.2f} | Promedio: ${r['balance_promedio']:,.2f}")
else:
    print(" No se encontraron tipos de cuenta.")

# ========== EJERCICIO 2.9 ==========
mostrar_titulo("2.9", "Clientes de alto valor (balance > 30k y >5 transacciones)")

pipeline_29 = [
    {"$unwind": "$transactions"},
    {"$group": {
        "_id": "$account_id",
        "balance_cuenta": {"$sum": {"$toDouble": "$transactions.total"}},
        "trans_cuenta": {"$sum": 1}
    }},
    {"$lookup": {
        "from": "customers",
        "localField": "_id",
        "foreignField": "accounts",
        "as": "cliente"
    }},
    {"$unwind": "$cliente"},
    {"$group": {
        "_id": "$cliente._id",
        "nombre": {"$first": "$cliente.name"},
        "email": {"$first": "$cliente.email"},
        "balance_total": {"$sum": "$balance_cuenta"},
        "transacciones_total": {"$sum": "$trans_cuenta"}
    }},
    {"$match": {
        "balance_total": {"$gt": 30000},
        "transacciones_total": {"$gt": 5}
    }},
    {"$project": {
        "nombre": 1,
        "email": 1,
        "balance_total": {"$round": ["$balance_total", 2]},
        "transacciones_total": 1,
        "_id": 0
    }},
    {"$sort": {"balance_total": -1}}
]

alto_valor = list(transacciones.aggregate(pipeline_29))
base_datos["high_value_customers"].drop()
if alto_valor:
    base_datos["high_value_customers"].insert_many(alto_valor)
    print(f"{len(alto_valor)} clientes de alto valor guardados en 'high_value_customers'")
    print("\nListado:")
    for c in alto_valor[:10]:
        print(f" {c['nombre']} – {c['email']}")
        print(f"      Balance: ${c['balance_total']:,.2f} | Transacciones: {c['transacciones_total']}")
else:
    print("ℹNo se encontraron clientes de alto valor.")

# ========== EJERCICIO 2.10 ==========
mostrar_titulo("2.10", f"Promedio mensual ultimo año (desde {fecha_limite_12m.strftime('%Y-%m-%d')}) y clasificacion")

pipeline_210 = [
    {"$unwind": "$transactions"},
    {"$match": {"transactions.date": {"$gte": fecha_limite_12m}}},
    {"$addFields": {
        "mes": {"$dateToString": {"format": "%Y-%m", "date": "$transactions.date"}}
    }},
    {"$group": {
        "_id": {"account_id": "$account_id", "mes": "$mes"},
        "trans_mes": {"$sum": 1}
    }},
    {"$group": {
        "_id": "$_id.account_id",
        "total_trans": {"$sum": "$trans_mes"}
    }},
    {"$addFields": {
        "promedio_mensual": {"$divide": ["$total_trans", 12]}
    }},
    {"$lookup": {
        "from": "customers",
        "localField": "_id",
        "foreignField": "accounts",
        "as": "cliente"
    }},
    {"$unwind": "$cliente"},
    {"$addFields": {
        "categoria": {
            "$switch": {
                "branches": [
                    {"case": {"$lt": ["$promedio_mensual", 2]}, "then": "infrequent"},
                    {"case": {"$and": [
                        {"$gte": ["$promedio_mensual", 2]},
                        {"$lte": ["$promedio_mensual", 5]}
                    ]}, "then": "regular"},
                    {"case": {"$gt": ["$promedio_mensual", 5]}, "then": "frequent"}
                ],
                "default": "sin datos"
            }
        }
    }},
    {"$project": {
        "nombre_completo": "$cliente.name",
        "promedio_mensual": {"$round": ["$promedio_mensual", 1]},
        "categoria": 1,
        "total_trans_anual": "$total_trans",
        "_id": 0
    }},
    {"$sort": {"promedio_mensual": -1}}
]

resultados_210 = list(transacciones.aggregate(pipeline_210))

print(f"Clientes activos en el ultimo año: {len(resultados_210)}")
if resultados_210:
    print("\nDistribucion por categoria:")
    categorias = {"infrequent": 0, "regular": 0, "frequent": 0, "sin datos": 0}
    for r in resultados_210:
        categorias[r['categoria']] += 1
    for cat, count in categorias.items():
        if count > 0:
            print(f"   {cat}: {count} clientes ({count/len(resultados_210)*100:.1f}%)")

    print("\nEjemplos destacados:")
    for r in resultados_210[:15]:
        print(f"   {r['nombre_completo']} – {r['categoria']}")
        print(f"      Promedio: {r['promedio_mensual']} trans/mes | Total anual: {r['total_trans_anual']}")
else:
    print("ℹNo hay transacciones en el periodo.")

# ========== CIERRE ==========
cliente.close()
print("\nConexion cerrada")