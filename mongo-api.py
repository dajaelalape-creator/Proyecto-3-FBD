from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from bson import ObjectId
from datetime import datetime, timezone
from typing import Optional
import os

app = FastAPI(title="API Reputación - Wheels Alpes")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

MONGO_URI = os.environ.get(
    "MONGO_URI",
    "mongodb://ISIS2304E11202620:NdEUQzI9VM3Q@157.253.236.88:8087"
)
client = MongoClient(MONGO_URI)
db = client["ISIS2304E11202620"]
print("Base de datos utilizada:", db.name)


def serializar_doc(doc: dict) -> dict:
    if "_id" in doc:
        doc["_id"] = str(doc["_id"])
    return doc


@app.get("/")
def inicio():
    return {"estado": "API de Wheels Alpes funcionando correctamente", "db": db.name}


@app.post("/resenas")
def crear_resena(datos: dict):
    try:
        datos["estado"] = datos.get("estado", "publicada")
        datos["destacada"] = bool(datos.get("destacada", False))
        datos["utilidad"] = int(datos.get("utilidad", 0))
        datos["calificacion"] = int(datos["calificacion"])
        datos["idViaje"] = int(datos["idViaje"])
        datos["idConductor"] = int(datos["idConductor"])
        datos["idPasajero"] = int(datos["idPasajero"])
        datos["idLocalidadOrigen"] = int(datos["idLocalidadOrigen"])
        datos["fechaCreacion"] = datetime.now(timezone.utc)

        for campo_opcional in ["respuesta", "fechaEdicion", "fechaEliminacion", "eliminadaPor"]:
            if campo_opcional in datos and datos[campo_opcional] is None:
                del datos[campo_opcional]

        resultado = db["resenas"].insert_one(datos)
        return {"mensaje": "Reseña registrada correctamente", "_id": str(resultado.inserted_id)}
    except PyMongoError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/resenas/{resena_id}")
def editar_resena(resena_id: str, datos: dict):
    try:
        cambios = {"fechaEdicion": datetime.now(timezone.utc)}
        if "calificacion" in datos:
            cambios["calificacion"] = int(datos["calificacion"])
        if "comentario" in datos:
            cambios["comentario"] = datos["comentario"]

        resultado = db["resenas"].update_one(
            {"_id": ObjectId(resena_id), "estado": "publicada"},
            {"$set": cambios}
        )
        if resultado.matched_count == 0:
            raise HTTPException(status_code=404, detail="Reseña no encontrada o ya eliminada")
        return {"mensaje": "Reseña actualizada correctamente"}
    except PyMongoError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/resenas/{resena_id}")
def eliminar_resena(resena_id: str, eliminadaPor: str = "pasajero"):
    try:
        resultado = db["resenas"].update_one(
            {"_id": ObjectId(resena_id), "estado": "publicada"},
            {
                "$set": {
                    "estado": "eliminada",
                    "fechaEliminacion": datetime.now(timezone.utc),
                    "eliminadaPor": eliminadaPor
                }
            }
        )
        if resultado.matched_count == 0:
            raise HTTPException(status_code=404, detail="Reseña no encontrada o ya eliminada")
        return {"mensaje": "Reseña eliminada correctamente"}
    except PyMongoError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/conductores/{id_conductor}/resenas")
def get_resenas_conductor(
    id_conductor: int,
    calificacion: Optional[int] = None,
    orden: str = "recientes"
):
    filtro = {"idConductor": id_conductor, "estado": "publicada"}
    if calificacion is not None:
        filtro["calificacion"] = calificacion

    criterio_orden = [("fechaCreacion", -1)]
    if orden == "utilidad":
        criterio_orden = [("utilidad", -1), ("fechaCreacion", -1)]
    elif orden == "destacadas":
        criterio_orden = [("destacada", -1), ("fechaCreacion", -1)]

    docs = list(db["resenas"].find(filtro).sort(criterio_orden))
    return [serializar_doc(d) for d in docs]


@app.put("/resenas/{resena_id}/respuesta")
def responder_resena(resena_id: str, datos: dict):
    try:
        resena = db["resenas"].find_one({"_id": ObjectId(resena_id), "estado": "publicada"})
        if not resena:
            raise HTTPException(status_code=404, detail="Reseña no encontrada")

        ahora = datetime.now(timezone.utc)
        if "respuesta" in resena and resena["respuesta"] is not None:
            cambios = {
                "respuesta.texto": datos["texto"],
                "respuesta.fechaEdicion": ahora
            }
        else:
            cambios = {
                "respuesta": {
                    "texto": datos["texto"],
                    "fechaRespuesta": ahora
                }
            }

        db["resenas"].update_one({"_id": ObjectId(resena_id)}, {"$set": cambios})
        return {"mensaje": "Respuesta guardada correctamente"}
    except PyMongoError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/resenas/{resena_id}/destacar")
def destacar_resena(resena_id: str, destacada: bool = True):
    resultado = db["resenas"].update_one(
        {"_id": ObjectId(resena_id), "estado": "publicada"},
        {"$set": {"destacada": destacada}}
    )
    if resultado.matched_count == 0:
        raise HTTPException(status_code=404, detail="Reseña no encontrada")
    return {"mensaje": "Estado destacado actualizado"}


@app.put("/resenas/{resena_id}/utilidad")
def votar_utilidad_resena(resena_id: str):
    resultado = db["resenas"].update_one(
        {"_id": ObjectId(resena_id), "estado": "publicada"},
        {"$inc": {"utilidad": 1}}
    )
    if resultado.matched_count == 0:
        raise HTTPException(status_code=404, detail="Reseña no encontrada")
    return {"mensaje": "Voto de utilidad registrado"}


@app.post("/calificaciones")
def crear_calificacion(datos: dict):
    try:
        datos["idViaje"] = int(datos["idViaje"])
        datos["idConductor"] = int(datos["idConductor"])
        datos["idPasajero"] = int(datos["idPasajero"])
        datos["calificacion"] = int(datos["calificacion"])
        datos["fecha"] = datetime.now(timezone.utc)

        if "comentario" in datos and (datos["comentario"] is None or datos["comentario"].strip() == ""):
            del datos["comentario"]

        resultado = db["calificaciones"].insert_one(datos)
        return {"mensaje": "Calificación registrada correctamente", "_id": str(resultado.inserted_id)}
    except PyMongoError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/pasajeros/{id_pasajero}/calificaciones")
def get_calificaciones_pasajero(id_pasajero: int):
    docs = list(db["calificaciones"].find({"idPasajero": id_pasajero}).sort("fecha", -1))
    return [serializar_doc(d) for d in docs]


@app.get("/reportes/top-conductores")
def rfc1_top_conductores(
    fecha_inicio: str = "2026-01-01T05:00:00Z",
    fecha_fin: str = "2027-01-01T05:00:00Z",
    id_localidad: Optional[int] = None
):
    dt_inicio = datetime.fromisoformat(fecha_inicio.replace("Z", "+00:00"))
    dt_fin = datetime.fromisoformat(fecha_fin.replace("Z", "+00:00"))

    filtro_match = {
        "estado": "publicada",
        "fechaCreacion": {"$gte": dt_inicio, "$lt": dt_fin}
    }
    if id_localidad is not None:
        filtro_match["idLocalidadOrigen"] = id_localidad

    pipeline = [
        {"$match": filtro_match},
        {
            "$group": {
                "_id": "$idConductor",
                "nombreConductor": {"$first": "$nombreConductor"},
                "calificacionPromedio": {"$avg": "$calificacion"},
                "totalResenas": {"$sum": 1}
            }
        },
        {"$sort": {"calificacionPromedio": -1, "totalResenas": -1, "_id": 1}},
        {"$limit": 10},
        {
            "$project": {
                "_id": 0,
                "idConductor": "$_id",
                "nombreConductor": 1,
                "calificacionPromedio": {"$round": ["$calificacionPromedio", 2]},
                "totalResenas": 1
            }
        }
    ]
    return list(db["resenas"].aggregate(pipeline))


@app.get("/reportes/conductores/{id_conductor}/evolucion")
def rfc2_evolucion_conductor(
    id_conductor: int,
    fecha_inicio: str = "2026-01-01T05:00:00Z",
    fecha_fin: str = "2027-01-01T05:00:00Z"
):
    dt_inicio = datetime.fromisoformat(fecha_inicio.replace("Z", "+00:00"))
    dt_fin = datetime.fromisoformat(fecha_fin.replace("Z", "+00:00"))

    pipeline = [
        {
            "$match": {
                "idConductor": id_conductor,
                "estado": "publicada",
                "fechaCreacion": {"$gte": dt_inicio, "$lt": dt_fin}
            }
        },
        {
            "$group": {
                "_id": {"$month": {"date": "$fechaCreacion", "timezone": "America/Bogota"}},
                "calificacionPromedio": {"$avg": "$calificacion"}
            }
        },
        {"$sort": {"_id": 1}},
        {
            "$project": {
                "_id": 0,
                "mes": "$_id",
                "calificacionPromedio": {"$round": ["$calificacionPromedio", 2]}
            }
        }
    ]
    return list(db["resenas"].aggregate(pipeline))


@app.get("/reportes/universidades/{universidad}/conductores")
def rfc3_conductores_universidad(universidad: str):
    pipeline = [
        {"$match": {"universidadConductor": universidad, "estado": "publicada"}},
        {
            "$group": {
                "_id": "$idConductor",
                "nombreConductor": {"$first": "$nombreConductor"},
                "calificacionPromedio": {"$avg": "$calificacion"},
                "totalResenas": {"$sum": 1},
                "resenasRespondidas": {
                    "$sum": {
                        "$cond": [
                            {"$ne": [{"$ifNull": ["$respuesta.texto", None]}, None]},
                            1,
                            0
                        ]
                    }
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "idConductor": "$_id",
                "nombreConductor": 1,
                "calificacionPromedio": {"$round": ["$calificacionPromedio", 2]},
                "totalResenas": 1,
                "porcentajeRespondidas": {
                    "$round": [
                        {"$multiply": [{"$divide": ["$resenasRespondidas", "$totalResenas"]}, 100]},
                        1
                    ]
                }
            }
        },
        {"$sort": {"calificacionPromedio": -1}}
    ]
    return list(db["resenas"].aggregate(pipeline))


@app.get("/reportes/promedios-zona")
def rfc3_promedios_zona():
    pipeline = [
        {"$match": {"estado": "publicada"}},
        {
            "$group": {
                "_id": "$idLocalidadOrigen",
                "nombreLocalidad": {"$first": "$nombreLocalidadOrigen"},
                "promedioZonal": {"$avg": "$calificacion"}
            }
        },
        {
            "$project": {
                "_id": 0,
                "idLocalidad": "$_id",
                "nombreLocalidad": 1,
                "promedioZonal": {"$round": ["$promedioZonal", 2]}
            }
        }
    ]
    return list(db["resenas"].aggregate(pipeline))


@app.get("/tableros/conductor/{id_conductor}")
def rfa1_tablero_conductor(
    id_conductor: int,
    fecha_inicio: str = "2026-01-01T05:00:00Z",
    fecha_fin: str = "2027-01-01T05:00:00Z"
):
    dt_inicio = datetime.fromisoformat(fecha_inicio.replace("Z", "+00:00"))
    dt_fin = datetime.fromisoformat(fecha_fin.replace("Z", "+00:00"))

    pipeline_indicadores = [
        {
            "$match": {
                "idConductor": id_conductor,
                "fechaCreacion": {"$gte": dt_inicio, "$lt": dt_fin}
            }
        },
        {
            "$group": {
                "_id": "$idConductor",
                "calificacionPromedio": {
                    "$avg": {"$cond": [{"$eq": ["$estado", "publicada"]}, "$calificacion", None]}
                },
                "totalResenas": {"$sum": 1},
                "resenasRespondidas": {
                    "$sum": {
                        "$cond": [{"$ne": [{"$ifNull": ["$respuesta.texto", None]}, None]}, 1, 0]
                    }
                },
                "resenasEliminadas": {
                    "$sum": {"$cond": [{"$eq": ["$estado", "eliminada"]}, 1, 0]}
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "idConductor": "$_id",
                "calificacionPromedio": {"$round": ["$calificacionPromedio", 2]},
                "totalResenas": 1,
                "resenasEliminadas": 1,
                "porcentajeRespondidas": {
                    "$round": [
                        {"$multiply": [{"$divide": ["$resenasRespondidas", "$totalResenas"]}, 100]},
                        1
                    ]
                }
            }
        }
    ]

    pipeline_evolucion = [
        {
            "$match": {
                "idConductor": id_conductor,
                "estado": "publicada",
                "fechaCreacion": {"$gte": dt_inicio, "$lt": dt_fin}
            }
        },
        {
            "$group": {
                "_id": {
                    "anio": {"$year": {"date": "$fechaCreacion", "timezone": "America/Bogota"}},
                    "mes": {"$month": {"date": "$fechaCreacion", "timezone": "America/Bogota"}}
                },
                "calificacionPromedio": {"$avg": "$calificacion"}
            }
        },
        {"$sort": {"_id.anio": 1, "_id.mes": 1}},
        {
            "$project": {
                "_id": 0,
                "anio": "$_id.anio",
                "mes": "$_id.mes",
                "calificacionPromedio": {"$round": ["$calificacionPromedio", 2]}
            }
        }
    ]

    indicadores = list(db["resenas"].aggregate(pipeline_indicadores))
    evolucion = list(db["resenas"].aggregate(pipeline_evolucion))
    return {
        "indicadores": indicadores[0] if indicadores else None,
        "evolucion": evolucion
    }


@app.get("/tableros/pasajero/{id_pasajero}")
def rfa2_tablero_pasajero(
    id_pasajero: int,
    fecha_inicio: str = "2026-01-01T05:00:00Z",
    fecha_fin: str = "2027-01-01T05:00:00Z"
):
    dt_inicio = datetime.fromisoformat(fecha_inicio.replace("Z", "+00:00"))
    dt_fin = datetime.fromisoformat(fecha_fin.replace("Z", "+00:00"))

    pipeline_escritas = [
        {
            "$match": {
                "idPasajero": id_pasajero,
                "fechaCreacion": {"$gte": dt_inicio, "$lt": dt_fin}
            }
        },
        {
            "$group": {
                "_id": "$idPasajero",
                "totalResenasEscritas": {"$sum": 1},
                "calificacionPromedioOtorgada": {"$avg": "$calificacion"},
                "resenasRespondidas": {
                    "$sum": {
                        "$cond": [{"$ne": [{"$ifNull": ["$respuesta.texto", None]}, None]}, 1, 0]
                    }
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "idPasajero": "$_id",
                "totalResenasEscritas": 1,
                "calificacionPromedioOtorgada": {"$round": ["$calificacionPromedioOtorgada", 2]},
                "resenasRespondidas": 1
            }
        }
    ]

    pipeline_recibidas = [
        {
            "$match": {
                "idPasajero": id_pasajero,
                "fecha": {"$gte": dt_inicio, "$lt": dt_fin}
            }
        },
        {
            "$group": {
                "_id": "$idPasajero",
                "calificacionPromedioRecibida": {"$avg": "$calificacion"}
            }
        },
        {
            "$project": {
                "_id": 0,
                "idPasajero": "$_id",
                "calificacionPromedioRecibida": {"$round": ["$calificacionPromedioRecibida", 2]}
            }
        }
    ]

    escritas = list(db["resenas"].aggregate(pipeline_escritas))
    recibidas = list(db["calificaciones"].aggregate(pipeline_recibidas))
    return {
        "resenasEscritas": escritas[0] if escritas else None,
        "calificacionesRecibidas": recibidas[0] if recibidas else None
    }
    
# ==========================================
# RF5 - HISTORIAL DE RESEÑAS DEL PASAJERO
# ==========================================

@app.get("/pasajeros/{id_pasajero}/resenas")
def get_resenas_pasajero(id_pasajero: int):
    docs = list(
        db["resenas"].find(
            {"idPasajero": id_pasajero}
        ).sort("fechaCreacion", -1)
    )

    return [serializar_doc(d) for d in docs]


# ==========================================
# RF2 - CONSULTAR UNA RESEÑA POR SU ID
# ==========================================

@app.get("/resenas/{resena_id}")
def get_resena(resena_id: str):

    if not ObjectId.is_valid(resena_id):
        raise HTTPException(
            status_code=400,
            detail="Identificador invalido"
        )

    resena = db["resenas"].find_one(
        {"_id": ObjectId(resena_id)}
    )

    if not resena:
        raise HTTPException(
            status_code=404,
            detail="Resena no encontrada"
        )

    return serializar_doc(resena)


# ==========================================
# RF9 - HISTORIAL DE RESEÑAS DEL CONDUCTOR
# ==========================================

@app.get("/conductores/{id_conductor}/historial-resenas")
def get_historial_resenas(
    id_conductor: int,
    orden: str = "fecha"
):

    criterio_orden = [("fechaCreacion", -1)]

    if orden == "calificacion":
        criterio_orden = [
            ("calificacion", -1),
            ("fechaCreacion", -1)
        ]

    docs = list(
        db["resenas"].find(
            {"idConductor": id_conductor}
        ).sort(criterio_orden)
    )

    return [serializar_doc(d) for d in docs]